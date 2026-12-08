"""Facetas de pesquisa que não modificam a vaga nem a pontuação."""

import re
import unicodedata
from dataclasses import dataclass
from html import unescape

STATUS_TODAS = "Todas"
STATUS_NAO_VISUALIZADAS = "Não visualizadas"
STATUS_VISUALIZADAS = "Visualizadas"
FILTROS_VISUALIZACAO = (STATUS_TODAS, STATUS_NAO_VISUALIZADAS, STATUS_VISUALIZADAS)
_STATUS_POR_FILTRO = {
    STATUS_NAO_VISUALIZADAS: "NOVA",
    STATUS_VISUALIZADAS: "JÁ VISUALIZADA",
}


def corresponde_ao_status(status, filtro):
    return filtro == STATUS_TODAS or status == _STATUS_POR_FILTRO[filtro]


_MODALIDADES = {
    "remoto": "Remoto", "remote": "Remoto",
    "hibrido": "Híbrido", "hybrid": "Híbrido",
    "presencial": "Presencial", "on site": "Presencial", "onsite": "Presencial",
}

_SENIORIDADES = {
    "Estágio": r"estagio|estagiari[oa]s?|internship|intern",
    "Júnior": r"junior|jr",
    "Pleno": r"pleno|mid[\s\-–—]*level",
    "Sênior": r"senior|sr",
}
_PADROES_NIVEL = {
    nivel: re.compile(r"\b(?:" + termos + r")\b")
    for nivel, termos in _SENIORIDADES.items()
}
_NIVEL = r"\b(?:" + "|".join(_SENIORIDADES.values()) + r")\b"
_FAIXA_NIVEL = _NIVEL + r"(?:\s*(?:/|–|—|-|,|\bou\b|\bor\b)\s*" + _NIVEL + r")*"
_NIVEL_EXPLICITO = re.compile(
    r"\b(?:senioridade|seniority|nivel(?: da vaga)?|level)\s*[:=–—-]\s*"
    r"(?P<rotulo>" + _FAIXA_NIVEL + r")"
    r"|\b(?:(?:vaga|posicao|cargo|perfil|role|position|opening)\s+"
    r"(?:(?:de|para|of|for)\s+)?|(?:buscamos|procuramos|hiring|seeking)\s+(?:(?:um|uma|a|an)\s+)?)"
    r"(?:(?:qa|engineer|analista|engenheir[oa]|tester|developer|automation|profissional|de|testes|quality|assurance)\s+){0,5}"
    r"(?P<contexto>" + _FAIXA_NIVEL + r")"
)


@dataclass(frozen=True)
class FacetasVaga:
    modalidade: str
    cargo: str
    senioridade: str
    tecnologias: tuple[str, ...]


def normalizar_texto_filtro(texto):
    texto = unicodedata.normalize("NFKD", str(texto or "").casefold())
    return " ".join("".join(c for c in texto if not unicodedata.combining(c)).split())


def normalizar_modalidade(modalidade):
    termo = re.sub(r"[-‐‑–—_]+", " ", normalizar_texto_filtro(modalidade))
    return _MODALIDADES.get(" ".join(termo.split()), "Não informada")


def _niveis_em(texto):
    return {nivel for nivel, padrao in _PADROES_NIVEL.items() if padrao.search(texto)}


def classificar_senioridade(titulo, descricao):
    niveis = _niveis_em(normalizar_texto_filtro(titulo))
    if not niveis:
        descricao = re.sub(r"<[^>]+>", " ", unescape(str(descricao or "")))
        for evidencia in _NIVEL_EXPLICITO.finditer(normalizar_texto_filtro(descricao)):
            niveis.update(_niveis_em(evidencia["rotulo"] or evidencia["contexto"]))
    return next(iter(niveis)) if len(niveis) == 1 else "Não identificada"


def facetas_da_vaga(item):
    vaga = item["vaga"]
    descricao = re.sub(r"<[^>]+>", " ", unescape(str(vaga.descricao or "")))
    texto = normalizar_texto_filtro(f"{vaga.titulo} {descricao}")
    tecnologias = [
        nome for nome in item.get("tecnologias_exigidas", []) if re.search(
            rf"(?<!\w){re.escape(normalizar_texto_filtro(nome))}(?!\w)", texto
        )
    ]
    # Os mesmos aliases não aparecem como opções diferentes na pesquisa.
    tecnologias = tuple(dict.fromkeys(
        "JavaScript" if nome.casefold() in {"js", "javascript"} else nome
        for nome in tecnologias
    ))
    return FacetasVaga(
        normalizar_modalidade(vaga.modelo_trabalho),
        vaga.titulo,
        classificar_senioridade(vaga.titulo, descricao),
        tecnologias,
    )


def opcoes_por_nome(nomes):
    por_nome = {}
    for nome in nomes:
        chave = normalizar_texto_filtro(nome)
        if chave:
            por_nome.setdefault(chave, nome)
    return [por_nome[chave] for chave in sorted(por_nome)]


def corresponde_aos_filtros(facetas, selecoes):
    valores = (
        (facetas.modalidade,), (facetas.cargo,),
        (facetas.senioridade,), facetas.tecnologias,
    )
    return all(
        not selecionados
        or any(normalizar_texto_filtro(valor) in selecionados for valor in categoria)
        for selecionados, categoria in zip(selecoes, valores, strict=True)
    )


def motivo_fora_do_escopo(vaga, perfil, compatibilidade_cargo):
    """Aplica critérios explícitos do perfil sem alterar o cálculo de pontuação."""
    if perfil.get("cargo_alvo") and not compatibilidade_cargo:
        return "Cargo fora do perfil"

    modalidade = normalizar_modalidade(perfil.get("modelo_trabalho"))
    if modalidade != "Não informada" and normalizar_modalidade(vaga.modelo_trabalho) != modalidade:
        return "Modalidade diferente ou não informada"

    pais = normalizar_texto_filtro(perfil.get("pais"))
    if not pais:
        return None
    metadata = vaga.metadados
    regioes = []
    for campo in ("pais", "localizacao"):
        valor = metadata.get(campo)
        regioes.extend(valor if isinstance(valor, (list, tuple)) else [valor])
    aliases = {pais, "worldwide", "anywhere in the world", "global"}
    if pais in {"br", "brasil", "brazil"}:
        aliases.update({"br", "brasil", "brazil", "latam", "latin america", "america latina", "south america"})
    for regiao in regioes:
        termos = re.split(r"[,;|/]", normalizar_texto_filtro(regiao))
        if any(termo.strip() in aliases for termo in termos):
            return None
    return "Residência elegível não confirmada pela fonte"
