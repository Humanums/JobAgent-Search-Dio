"""Classificação determinística sobre as identidades já usadas na coleta."""

import hashlib
import json
import re
from collections import Counter, defaultdict
from html import unescape
from urllib.parse import parse_qs, urlsplit

from app.jobs.identity import (
    PREFIXO,
    conflito_de_ids,
    grupos_por_identidade,
    links_canonicos,
    normalizar_texto,
)
from app.jobs.job import Job
from app.services.job_filters import normalizar_modalidade


PREFIXO_REVISAO = PREFIXO + "revisao:"


def _empresa(vaga):
    nome = normalizar_texto(vaga.empresa)
    return "" if nome == "empresa nao informada" else nome


def _descricao(vaga):
    return normalizar_texto(re.sub(r"<[^>]+>", " ", unescape(str(vaga.descricao or ""))))


def _contem_texto(a, b):
    return f" {a} " in f" {b} "


def _ids_na_url(vaga):
    identificadores = defaultdict(set)
    for link in links_canonicos(vaga):
        partes = urlsplit(link)
        valores = parse_qs(partes.query).get("id", ())
        if valores:
            identificadores[partes.netloc, partes.path].update(valores)
    return identificadores


def conflitos_materiais(vaga, outra):
    empresa, outra_empresa = _empresa(vaga), _empresa(outra)
    titulo, outro_titulo = normalizar_texto(vaga.titulo), normalizar_texto(outra.titulo)
    descricao, outra_descricao = _descricao(vaga), _descricao(outra)
    modo = normalizar_modalidade(vaga.modelo_trabalho)
    outro_modo = normalizar_modalidade(outra.modelo_trabalho)
    evidencias = []
    ids, outros_ids = _ids_na_url(vaga), _ids_na_url(outra)
    if any(ids[rota].isdisjoint(outros_ids[rota]) for rota in ids.keys() & outros_ids.keys()):
        evidencias.append("Identificadores da URL são diferentes.")
    if empresa and outra_empresa and empresa != outra_empresa:
        evidencias.append("Empresas informadas são diferentes.")
    if titulo and outro_titulo and titulo != outro_titulo:
        evidencias.append("Cargos informados são diferentes.")
    if modo != outro_modo and "Não informada" not in {modo, outro_modo}:
        evidencias.append("Modalidades informadas são diferentes.")
    if descricao and outra_descricao and not (
        _contem_texto(descricao, outra_descricao) or _contem_texto(outra_descricao, descricao)
    ):
        evidencias.append("Descrições divergem sem que uma seja trecho da outra.")
    return evidencias


def _metadados_completos(vaga):
    return bool(_empresa(vaga) and normalizar_texto(vaga.titulo) and _descricao(vaga))


def _compativel(vaga, outra, chaves_comuns):
    if conflitos_materiais(vaga, outra):
        return False
    # Título e empresa isolados não bastam quando não há URL nem ID.
    if all(chave.startswith(PREFIXO + "texto:") for chave in chaves_comuns):
        return _metadados_completos(vaga) and _metadados_completos(outra)
    return True


def _titulos_semelhantes(a, b):
    if not a or not b:
        return False
    if _contem_texto(a, b) or _contem_texto(b, a):
        return True
    # Uma inserção, remoção ou substituição preserva uma pequena variação
    # ortográfica. Essa evidência serve apenas para pedir revisão.
    if len(a) > len(b):
        a, b = b, a
    if len(b) - len(a) > 1:
        return False
    inicio = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), len(a))
    return a[inicio + (len(a) == len(b)):] == b[inicio + 1:]


def _origem(fonte, vaga):
    return {
        "fonte": fonte,
        "id_fonte": getattr(vaga, "id_fonte", None),
        "link": vaga.link,
        "links_alternativos": list(getattr(vaga, "links_alternativos", ())),
    }


def _referencia(chave, fonte, vaga):
    return {
        "chave": chave,
        "titulo": vaga.titulo,
        "empresa": vaga.empresa,
        "descricao": vaga.descricao,
        "modalidade": vaga.modelo_trabalho,
        **_origem(fonte, vaga),
    }


def _decisao(categoria, motivo, evidencias, referencias=()):
    return {
        "classificacao": categoria,
        "vaga_referencia": referencias[0]["chave"] if referencias else None,
        "motivo": motivo,
        "evidencias": list(dict.fromkeys(evidencias)),
        "referencias": list(referencias),
        "requer_aprovacao": categoria == "REVISAR",
    }


def _evidencias_identidade(chaves):
    evidencias = []
    if any(chave.startswith(PREFIXO + "id:") for chave in chaves):
        evidencias.append("Mesmo identificador na mesma fonte.")
    if any(chave.startswith(PREFIXO + "url:") for chave in chaves):
        evidencias.append("URL canônica compartilhada, incluindo links alternativos.")
    if any(chave.startswith(PREFIXO + "texto:") for chave in chaves):
        evidencias.append("Metadados normalizados idênticos sem URL ou ID.")
    return evidencias


def _evidencias_revisao(vaga, outra, chaves, outras_chaves, urls, outras_urls):
    empresa, outra_empresa = _empresa(vaga), _empresa(outra)
    titulo, outro_titulo = normalizar_texto(vaga.titulo), normalizar_texto(outra.titulo)
    comuns = chaves & outras_chaves
    url_comum = not urls.isdisjoint(outras_urls)
    if not (comuns or url_comum or (
        empresa and empresa == outra_empresa and _titulos_semelhantes(titulo, outro_titulo)
    )):
        return []
    chaves = comuns if _metadados_completos(vaga) and _metadados_completos(outra) else {
        chave for chave in comuns if not chave.startswith(PREFIXO + "texto:")
    }
    evidencias = _evidencias_identidade(chaves)
    if url_comum and not any(chave.startswith(PREFIXO + "url:") for chave in comuns):
        evidencias.append("URL canônica compartilhada com metadados divergentes.")
    if conflito_de_ids(chaves, outras_chaves):
        evidencias.append("Identificadores diferentes na mesma fonte.")
    if empresa and empresa == outra_empresa:
        evidencias.append("Empresa equivalente.")
    if titulo and titulo == outro_titulo:
        evidencias.append("Cargo equivalente.")
    elif _titulos_semelhantes(titulo, outro_titulo):
        evidencias.append("Pequena variação no título.")
    if urls and outras_urls and not url_comum:
        evidencias.append("URLs de candidatura distintas.")
    if not _metadados_completos(vaga) or not _metadados_completos(outra):
        evidencias.append("Metadados insuficientes para confirmar equivalência.")
    evidencias.extend(conflitos_materiais(vaga, outra))
    return evidencias


def assinaturas_de_revisao(grupo):
    assinaturas = set()
    for fonte, vaga, chaves in grupo.ocorrencias:
        dados = json.dumps(
            (fonte.casefold(), sorted(chaves), normalizar_texto(vaga.titulo),
             _empresa(vaga), _descricao(vaga), normalizar_modalidade(vaga.modelo_trabalho)),
            ensure_ascii=False,
        )
        assinaturas.add(PREFIXO_REVISAO + hashlib.sha256(dados.encode("utf-8")).hexdigest())
    return assinaturas


def _separar_chaves_em_conflito(grupos):
    principais = Counter(grupo.principal for grupo in grupos)
    assinaturas = [assinaturas_de_revisao(grupo) for grupo in grupos]
    repeticoes = Counter(assinatura for grupo in assinaturas for assinatura in grupo)
    ordinais = Counter()
    for grupo, opcoes in zip(grupos, assinaturas, strict=True):
        if principais[grupo.principal] < 2:
            continue
        assinatura = min(opcoes)
        # Sem um traço exclusivo, a ordem serve só para exibir ambos os
        # cartões. Uma marcação por posição não sobreviveria a outra coleta.
        if repeticoes[assinatura] > 1:
            ordinais[assinatura] += 1
            grupo.marcacao_segura = False
            assinatura += f":{ordinais[assinatura]}"
        grupo.principal = assinatura
        grupo.chaves.add(assinatura)


def classificar_oportunidades(vagas):
    grupos = grupos_por_identidade(vagas, compativel=_compativel)
    _separar_chaves_em_conflito(grupos)
    por_empresa, por_url, por_chave = defaultdict(set), defaultdict(set), defaultdict(set)
    urls = [
        set().union(*(links_canonicos(vaga) for _, vaga, _ in grupo.ocorrencias))
        for grupo in grupos
    ]
    for posicao, grupo in enumerate(grupos):
        empresa = _empresa(grupo.vaga)
        if empresa:
            por_empresa[empresa].add(posicao)
        for url in urls[posicao]:
            por_url[url].add(posicao)
        for chave in grupo.chaves:
            por_chave[chave].add(posicao)

    resultados = []
    for posicao, grupo in enumerate(grupos):
        candidatos = set(por_empresa.get(_empresa(grupo.vaga), ()))
        for url in urls[posicao]:
            candidatos.update(por_url[url])
        for chave in grupo.chaves:
            candidatos.update(por_chave[chave])
        candidatos.discard(posicao)
        referencias = []
        evidencias = []
        for indice in sorted(candidatos):
            outro = grupos[indice]
            indicios = _evidencias_revisao(
                grupo.vaga, outro.vaga, grupo.chaves, outro.chaves, urls[posicao], urls[indice],
            )
            if indicios:
                referencias.append({
                    **_referencia(outro.principal, outro.fonte, outro.vaga),
                    "evidencias": list(dict.fromkeys(indicios)),
                })
                evidencias.extend(indicios)
        if referencias:
            decisao = _decisao(
                "REVISAR", "Há uma possível correspondência que precisa de análise humana.",
                evidencias, referencias,
            )
        elif len(grupo.ocorrencias) > 1:
            comuns = [
                chave for chave, total in Counter(
                    chave for _, _, chaves in grupo.ocorrencias for chave in chaves
                ).items() if total > 1
            ]
            decisao = _decisao(
                "REUTILIZAR", "As ocorrências equivalentes usam um único registro.",
                _evidencias_identidade(comuns), [_referencia(grupo.principal, grupo.fonte, grupo.vaga)],
            )
        else:
            decisao = _decisao(
                "CRIAR", "Nenhuma oportunidade equivalente ou semelhante foi encontrada.",
                ["Registro mantido com a identidade e a origem disponíveis."],
            )
        decisao["origens"] = [_origem(fonte, vaga) for fonte, vaga, _ in grupo.ocorrencias]
        resultados.append((grupo, decisao))
    return resultados


def classificar_vaga(vaga, fonte, existentes):
    for grupo, decisao in classificar_oportunidades([*existentes, (fonte, vaga)]):
        if any(ocorrencia is vaga for _, ocorrencia, _ in grupo.ocorrencias):
            return grupo, decisao
    raise RuntimeError("Oportunidade não encontrada após classificação.")


def vaga_do_historico(registro):
    return Job(
        registro.get("cargo") or registro.get("titulo", ""),
        registro.get("empresa", ""),
        registro.get("descricao", ""),
        registro.get("link", ""),
        registro.get("modelo_trabalho", ""),
    )


def considerar_historico(grupo, decisao, correspondencia, historico):
    if decisao["classificacao"] != "CRIAR":
        return decisao
    if correspondencia is not None:
        registro, chaves = correspondencia
        decisao_historica = _decisao(
            "REUTILIZAR", "A identidade já consta no histórico.",
            _evidencias_identidade(grupo.chaves & chaves) or ["Correspondência com a versão revisada no histórico."],
            [_referencia(registro.get("chave") or min(chaves), registro.get("fonte") or "",
                         vaga_do_historico(registro))],
        )
        return {**decisao, **decisao_historica}

    referencias = []
    evidencias = []
    urls = links_canonicos(grupo.vaga)
    for registro, chaves in historico:
        outra = vaga_do_historico(registro)
        indicios = _evidencias_revisao(
            grupo.vaga, outra, grupo.chaves, chaves, urls, links_canonicos(outra),
        )
        if indicios:
            referencia = _referencia(
                registro.get("chave") or (min(chaves) if chaves else None),
                registro.get("fonte") or "", outra,
            )
            referencias.append({**referencia, "evidencias": list(dict.fromkeys(indicios))})
            evidencias.extend(indicios)
    if referencias:
        return {**decisao, **_decisao(
            "REVISAR", "Há um registro histórico semelhante sem identidade confirmada.",
            evidencias, referencias,
        )}
    return decisao
