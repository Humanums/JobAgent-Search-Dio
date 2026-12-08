from datetime import datetime, timezone
from pathlib import Path

from app.jobs.identity import (
    PREFIXO,
    chaves_vaga,
    criar_chave_vaga,
    mesma_vaga,
    url_da_vaga,
)

from app.matcher.matcher import (
    analisar_tecnologias,
    analisar_cargo,
    analisar_modelo_trabalho,
    calcular_compatibilidade_geral,
    analisar_experiencia,
    extrair_anos_experiencia,
)

from app.services.job_classification import (
    PREFIXO_REVISAO,
    assinaturas_de_revisao,
    classificar_oportunidades,
    classificar_vaga,
    conflitos_materiais,
    considerar_historico,
    vaga_do_historico,
)
from app.sources.job_search import buscar_vagas
from app.sources.source_manager import collect_sources, record_runtime
from app.sources.source_registry import identifier_for
from app.services.job_filters import classificar_senioridade, motivo_fora_do_escopo
from app.sources.himalayas_source import buscar_vagas_himalayas
from app.sources.manual_source import criar_vaga_manual
from app.services.json_storage import (
    ErroPersistencia,
    bloquear_json,
    gravar_json_atomico,
    ler_json,
    ler_lista_json,
)


ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT_DIR / "data"

PROFILE_PATH = DATA_DIR / "profile.json"
PROFILE_EXAMPLE_PATH = DATA_DIR / "profile.example.json"
TECHNOLOGIES_PATH = DATA_DIR / "technologies.json"
HISTORY_PATH = DATA_DIR / "historico_vagas.json"


def carregar_perfil(caminho=None):
    if caminho is None:
        caminho = (
            PROFILE_PATH
            if PROFILE_PATH.exists()
            else PROFILE_EXAMPLE_PATH
        )

    perfil = ler_json(Path(caminho))

    if not isinstance(perfil, dict):
        raise ErroPersistencia("O perfil deve conter um objeto JSON.")

    if not isinstance(perfil.get("cargo_alvo"), list):
        raise ValueError("cargo_alvo deve ser uma lista.")

    if not isinstance(perfil.get("tecnologias"), list):
        raise ValueError("tecnologias deve ser uma lista.")

    return perfil


def carregar_catalogo(caminho=None):
    caminho = Path(caminho or TECHNOLOGIES_PATH)
    catalogo = ler_json(caminho)

    if not isinstance(catalogo, dict) or not isinstance(catalogo.get("tecnologias"), list):
        raise ValueError("Catálogo de tecnologias inválido.")

    return catalogo


def validar_vaga(vaga):
    titulo = str(getattr(vaga, "titulo", "") or "").strip()
    empresa = str(getattr(vaga, "empresa", "") or "").strip()

    if not titulo:
        raise ValueError("Vaga sem título.")

    if not empresa:
        raise ValueError("Vaga sem empresa.")

    return vaga


def preparar_vagas_manuais(vagas_manuais):
    if vagas_manuais is None:
        return []

    if isinstance(vagas_manuais, dict):
        vagas_manuais = [vagas_manuais]

    if not isinstance(vagas_manuais, list):
        raise ValueError("Vagas manuais devem ser uma lista.")

    vagas = []

    for item in vagas_manuais:
        if item is None:
            continue

        if isinstance(item, dict):
            vaga = criar_vaga_manual(
                titulo=item.get("titulo", ""),
                empresa=item.get("empresa", ""),
                descricao=item.get("descricao", ""),
                link=item.get("link", ""),
                modelo_trabalho=item.get(
                    "modelo_trabalho", "remoto"
                )
            )
        else:
            vaga = item

        vagas.append(validar_vaga(vaga))

    return vagas


def _ler_historico(caminho):
    historico = ler_lista_json(caminho)
    for item in historico:
        if item is None:
            continue
        if not isinstance(item, dict) or any(
            item.get(campo) is not None and not isinstance(item[campo], str)
            for campo in ("chave", "cargo", "titulo", "empresa", "link")
        ):
            raise ErroPersistencia(f"{caminho.name} contém um registro inválido.")
    return historico


def carregar_historico(caminho=HISTORY_PATH):
    caminho = Path(caminho)
    with bloquear_json(caminho):
        return [item for item in _ler_historico(caminho) if item is not None]


def _chaves_historico(item):
    chave = item.get("chave") or ""
    if chave.startswith(PREFIXO):
        aliases = item.get("chaves_identidade")
        return {chave} | (
            {alias for alias in aliases if isinstance(alias, str) and alias.startswith(PREFIXO)}
            if isinstance(aliases, list) else set()
        )
    link = item.get("link")
    if url_da_vaga(link) or item.get("descricao"):
        return {criar_chave_vaga(
            item.get("cargo") or item.get("titulo", ""), item.get("empresa", ""), link,
            descricao=item.get("descricao"), modalidade=item.get("modelo_trabalho"),
        )}
    # As chaves antigas sem URL válida não distinguem anúncios homônimos.
    return set()


def _visualizadas(historico, grupos):
    indice = {}
    por_principal = {}
    por_assinatura = {}
    for grupo in grupos:
        por_principal[grupo.principal] = grupo
        for chave in grupo.chaves:
            indice.setdefault(chave, set()).add(grupo.principal)
        if grupo.marcacao_segura:
            for assinatura in assinaturas_de_revisao(grupo):
                por_assinatura.setdefault(assinatura, set()).add(grupo.principal)

    visualizadas = {}
    for registro, chaves in historico:
        principal = registro.get("chave") or ""
        if principal.startswith(PREFIXO_REVISAO):
            # Uma marcação explícita de uma versão em conflito não é
            # transferida a outra versão por um ID ou URL compartilhados.
            correspondencias = por_assinatura.get(principal, set())
        else:
            anterior = vaga_do_historico(registro)
            correspondencias = {
                chave_atual for chave in chaves for chave_atual in indice.get(chave, ())
                if mesma_vaga(chaves, por_principal[chave_atual].chaves)
                and not conflitos_materiais(por_principal[chave_atual].vaga, anterior)
            }
            por_id = {
                chave_atual for chave_atual in correspondencias
                if any(chave.startswith(PREFIXO + "id:")
                       for chave in chaves & por_principal[chave_atual].chaves)
            }
            correspondencias = por_id or correspondencias
        if len(correspondencias) == 1:
            visualizadas[next(iter(correspondencias))] = (registro, chaves)
    return visualizadas


def _dados_oportunidade(fonte, vaga, coletada_em):
    dados = getattr(vaga, "metadados", {})
    return {
        "source_id": identifier_for(fonte),
        "fonte": fonte,
        "empresa_recrutadora": dados.get("empresa_recrutadora"),
        "id_original": getattr(vaga, "id_fonte", None),
        "empresa": vaga.empresa,
        "cargo": vaga.titulo,
        "descricao": vaga.descricao,
        "localizacao": dados.get("localizacao"),
        "pais": dados.get("pais"),
        "modalidade": vaga.modelo_trabalho,
        "publicada_em": dados.get("publicada_em"),
        "coletada_em": coletada_em,
        "senioridade": classificar_senioridade(vaga.titulo, vaga.descricao),
        "salario": dados.get("salario"),
        "url_original": dados.get("url_original") or vaga.link,
        "url_candidatura": dados.get("url_candidatura"),
        "situacao": dados.get("situacao", "publicada" if fonte != "Manual" else "cadastro_manual"),
    }


def executar_pipeline(
    perfil=None,
    catalogo=None,
    vagas_manuais=None,
    historico_path=HISTORY_PATH,
    ocultar_visualizadas=False
):
    """
    Integra as fontes de vagas, Matcher, ranking e histórico.

    A execução da busca não marca automaticamente vagas
    como visualizadas.
    """

    perfil = perfil if perfil is not None else carregar_perfil()
    catalogo = catalogo if catalogo is not None else carregar_catalogo()

    if not isinstance(perfil, dict):
        raise ValueError("Perfil profissional inválido.")

    if not isinstance(catalogo, dict):
        raise ValueError("Catálogo inválido.")

    tecnologias_catalogo = catalogo.get("tecnologias", [])

    if not isinstance(tecnologias_catalogo, list):
        raise ValueError("Lista de tecnologias inválida.")

    anos_perfil = float(
        perfil.get("experiencia_qa_anos") or 0
    )

    try:
        historico = carregar_historico(historico_path)
        erro_historico = None
    except ErroPersistencia as erro:
        historico = []
        erro_historico = str(erro)

    fontes = [
        ("Remotive", buscar_vagas),
        ("Himalayas", buscar_vagas_himalayas)
    ]

    metricas_fontes = {}
    vagas_coletadas, erros, status_fontes, contagens_fontes = collect_sources(fontes, validar_vaga, metrics=metricas_fontes, require_origin=True)

    # Entrada manual.
    try:
        manuais = preparar_vagas_manuais(vagas_manuais)

        vagas_coletadas.extend(
            ("Manual", vaga)
            for vaga in manuais
        )

        contagens_fontes["Manual"] = len(manuais)
        status_fontes["Manual"] = (
            "OK" if manuais else "NÃO UTILIZADA"
        )

    except Exception as erro:
        status_fontes["Manual"] = "ERRO"

        erros.append({
            "fonte": "Manual",
            "mensagem": str(erro)
        })

    # Deduplicação.
    vagas_unicas = classificar_oportunidades(vagas_coletadas)
    for grupo, _ in vagas_unicas:
        for nome in {nome for nome, _, _ in grupo.ocorrencias}:
            if nome in metricas_fontes:
                metricas_fontes[nome]["unicas"] += 1
    origens_coletadas = [
        {"fonte": nome, "cargo": registro.titulo,
         "url_original": registro.metadados.get("url_original") or registro.link,
         "url_candidatura": registro.metadados.get("url_candidatura")}
        for grupo, _ in vagas_unicas for nome, registro, _ in grupo.ocorrencias
    ]
    historico_com_chaves = [(item, _chaves_historico(item)) for item in historico]
    chaves_historico = _visualizadas(historico_com_chaves, [grupo for grupo, _ in vagas_unicas])

    resultados = []

    for grupo, decisao in vagas_unicas:
        fonte, vaga, chaves_identidade, chave = grupo.fonte, grupo.vaga, grupo.chaves, grupo.principal
        decisao = considerar_historico(grupo, decisao, chaves_historico.get(chave), historico_com_chaves)

        descricao = (
            str(vaga.titulo or "")
            + "\n"
            + str(vaga.descricao or "")
        )

        (
            tecnologias_vaga,
            tecnologias_encontradas,
            tecnologias_ausentes,
            percentual_tecnico
        ) = analisar_tecnologias(
            perfil.get("tecnologias", []),
            tecnologias_catalogo,
            descricao
        )

        anos_exigidos = extrair_anos_experiencia(descricao)

        percentual_experiencia = (
            analisar_experiencia(
                anos_perfil,
                anos_exigidos
            )
            if anos_exigidos > 0
            else 100
        )

        percentual_cargo = analisar_cargo(
            perfil.get("cargo_alvo", []),
            vaga.titulo
        )

        modelo_perfil = str(
            perfil.get("modelo_trabalho") or ""
        ).strip()

        modelo_vaga = str(
            vaga.modelo_trabalho or ""
        ).strip()

        # Ausência de informação de modalidade não penaliza.
        percentual_modelo = (
            analisar_modelo_trabalho(
                modelo_perfil,
                modelo_vaga
            )
            if modelo_perfil and modelo_vaga
            else 100
        )

        percentual_geral = calcular_compatibilidade_geral(
            percentual_tecnico,
            percentual_cargo,
            percentual_modelo,
            percentual_experiencia
        )

        if erro_historico:
            status = "HISTÓRICO INDISPONÍVEL"
        else:
            status = "JÁ VISUALIZADA" if chave in chaves_historico else "NOVA"

        fontes_compativeis = {nome for nome, _, _ in grupo.ocorrencias}
        if perfil.get("busca_estrita") is True:
            motivos_por_fonte = {}
            fontes_compativeis.clear()
            for nome, registro, _ in grupo.ocorrencias:
                motivo = motivo_fora_do_escopo(
                    registro, perfil, analisar_cargo(perfil.get("cargo_alvo", []), registro.titulo)
                )
                if motivo:
                    motivos_por_fonte.setdefault(nome, motivo)
                else:
                    fontes_compativeis.add(nome)
            for nome in motivos_por_fonte.keys() - fontes_compativeis:
                if nome in metricas_fontes:
                    motivo = motivos_por_fonte[nome]
                    exclusoes = metricas_fontes[nome].setdefault("fora_do_escopo", {})
                    exclusoes[motivo] = exclusoes.get(motivo, 0) + 1
            if not fontes_compativeis:
                continue

        if round(percentual_geral, 2) >= 60:
            for nome in fontes_compativeis:
                if nome in metricas_fontes:
                    metricas_fontes[nome]["compativeis"] += 1

        if ocultar_visualizadas and status == "JÁ VISUALIZADA":
            continue

        resultados.append({
            "vaga": vaga,
            "oportunidade": {"id_interno": chave, "tecnologias_exigidas": tecnologias_vaga,
                             **_dados_oportunidade(fonte, vaga, metricas_fontes.get(fonte, {}).get("last_query"))},
            **decisao,
            "metadados": getattr(vaga, "metadados", {}),
            "origens": [
                {**origem, "metadados": getattr(registro, "metadados", {}),
                 **_dados_oportunidade(nome, registro, metricas_fontes.get(nome, {}).get("last_query"))}
                for origem, (nome, registro, _) in zip(decisao["origens"], grupo.ocorrencias)
            ],
            "fonte": fonte,
            "chave": chave,
            "chaves_identidade": sorted(chaves_identidade),
            "marcacao_segura": grupo.marcacao_segura,
            "status": status,
            "compatibilidade_geral": round(
                percentual_geral, 2
            ),
            "compatibilidade_tecnica": round(
                percentual_tecnico, 2
            ),
            "compatibilidade_cargo": round(
                percentual_cargo, 2
            ),
            "compatibilidade_modelo": round(
                percentual_modelo, 2
            ),
            "anos_exigidos": anos_exigidos,
            "compatibilidade_experiencia": round(
                percentual_experiencia, 2
            ),
            "tecnologias_exigidas": tecnologias_vaga,
            "tecnologias_encontradas": tecnologias_encontradas,
            "tecnologias_ausentes": tecnologias_ausentes
        })

    resultados.sort(
        key=lambda item: item["compatibilidade_geral"],
        reverse=True
    )

    try:
        record_runtime(Path(historico_path).with_name("sources_runtime.json"), metricas_fontes)
    except (OSError, ValueError):
        erros.append({"fonte": "Estado das fontes", "mensagem": "Não foi possível registrar a última consulta."})

    return {
        "perfil": perfil,
        "resultados": resultados,
        "erros": erros,
        "erro_historico": erro_historico,
        "fontes": status_fontes,
        "contagens_fontes": contagens_fontes,
        "metricas_fontes": metricas_fontes,
        "origens_coletadas": origens_coletadas,
        "resumo": {
            "total_coletado": len(vagas_coletadas),
            "total_unico": len(vagas_unicas),
            "total_exibido": len(resultados),
            "novas": sum(
                item["status"] == "NOVA"
                for item in resultados
            ),
            "visualizadas": sum(
                item["status"] == "JÁ VISUALIZADA"
                for item in resultados
            ),
            "alta_aderencia": sum(
                item["compatibilidade_geral"] >= 75
                for item in resultados
            )
        }
    }


def marcar_vaga_visualizada(
    resultado,
    historico_path=HISTORY_PATH
):
    """
    Registra uma vaga como visualizada somente após
    uma ação explícita do usuário.
    """

    vaga = resultado.get("vaga")

    if vaga is None:
        raise ValueError("Resultado sem objeto Job.")

    return _registrar_visualizadas([resultado], historico_path)[0]


def _dados_visualizacao(resultado):
    fonte = resultado.get("fonte", "")
    vaga = resultado.get("vaga")
    if vaga is None:
        vaga = criar_vaga_manual(
            resultado.get("titulo") or resultado["cargo"], resultado["empresa"],
            resultado.get("descricao", ""), resultado.get("link", ""),
            resultado.get("modelo_trabalho", ""),
        )
    chaves = set(resultado.get("chaves_identidade") or chaves_vaga(vaga, fonte))
    return {
        "chave": resultado.get("chave") if resultado.get("chave") in chaves else min(chaves),
        "chaves_identidade": sorted(chaves),
        "cargo": vaga.titulo,
        "empresa": vaga.empresa,
        "link": vaga.link,
        "fonte": fonte,
        "origens": resultado.get("origens", []),
        "descricao": vaga.descricao,
        "modelo_trabalho": vaga.modelo_trabalho,
        "status": "JÁ VISUALIZADA",
        "data_visualizacao": datetime.now(timezone.utc).isoformat(),
    }


def _migrar_historico(historico):
    for item in historico:
        if item is None or (item.get("chave") or "").startswith(PREFIXO):
            continue
        chaves = _chaves_historico(item)
        if chaves:
            if item.get("chave"):
                item.setdefault("chave_legada", item["chave"])
            item["chave"] = min(chaves)
            item["chaves_identidade"] = sorted(chaves)


def _registrar_visualizadas(resultados, historico_path):
    registros = [_dados_visualizacao(item) for item in resultados]
    caminho = Path(historico_path)
    with bloquear_json(caminho):
        historico = _ler_historico(caminho)
        if registros:
            _migrar_historico(historico)
            for dados in registros:
                chaves = _chaves_historico(dados)
                registro = next((
                    item for item in historico
                    if item is not None and item.get("chave") == dados["chave"]
                    and mesma_vaga(chaves, _chaves_historico(item))
                    and not conflitos_materiais(vaga_do_historico(dados), vaga_do_historico(item))
                ), None)
                if registro is None:
                    historico.append(dados)
                else:
                    dados["chaves_identidade"] = sorted(chaves | _chaves_historico(registro))
                    registro.update(dados)
            gravar_json_atomico(caminho, historico)
    return registros


def registrar_visualizadas_cli(resultados, historico_path=HISTORY_PATH):
    """Registra em lote as vagas cuja marcação foi confirmada."""
    _registrar_visualizadas(
        [item for item in resultados if item.get("marcacao_segura", True)], historico_path
    )

# ==========================================
# PERSISTENCIA DAS VAGAS MANUAIS
# ==========================================

def _ler_vagas_manuais(caminho):
    dados = ler_lista_json(caminho)
    try:
        preparar_vagas_manuais(dados)
    except ValueError as erro:
        raise ErroPersistencia(f"{caminho.name} contém uma vaga inválida.") from erro
    return dados


def carregar_vagas_manuais(caminho=None):
    caminho = Path(caminho or DATA_DIR / "vagas_manuais.json")
    with bloquear_json(caminho):
        return [item for item in _ler_vagas_manuais(caminho) if item is not None]


def salvar_vagas_manuais(vagas_manuais, caminho=None):
    """Acrescenta vagas preservando o conteúdo mais recente do arquivo."""
    caminho = Path(caminho or DATA_DIR / "vagas_manuais.json")
    vagas = preparar_vagas_manuais(vagas_manuais)

    with bloquear_json(caminho):
        registros = _ler_vagas_manuais(caminho)
        total_anterior = len(registros)
        existentes = [("Manual", vaga) for vaga in preparar_vagas_manuais(registros)]
        for vaga in vagas:
            grupo, _ = classificar_vaga(vaga, "Manual", existentes)
            if len(grupo.ocorrencias) > 1:
                continue
            existentes.append(("Manual", vaga))
            registros.append({
                "titulo": vaga.titulo,
                "empresa": vaga.empresa,
                "descricao": str(vaga.descricao or ""),
                "link": str(vaga.link or "").strip(),
                "modelo_trabalho": str(
                    vaga.modelo_trabalho or "remoto"
                ).strip().lower(),
            })
        if len(registros) != total_anterior:
            gravar_json_atomico(caminho, registros)
    return [item for item in registros if item is not None]

