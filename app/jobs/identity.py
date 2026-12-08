"""Identidade compartilhada por fontes, cadastro e histórico."""

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


PREFIXO = "v2:"
RASTREAMENTO = {
    "_ga", "_gl", "dclid", "fbclid", "gad_campaignid", "gad_source", "gbraid",
    "gclid", "li_fat_id", "mc_cid", "mc_eid", "msclkid", "srsltid", "ttclid",
    "twclid", "wbraid", "yclid",
}
PAGINAS_GENERICAS = {
    "", "/apply", "/careers", "/careers/jobs", "/jobs", "/opportunities", "/vagas",
}


def normalizar_texto(texto):
    texto = unicodedata.normalize("NFD", str(texto or "").casefold())
    texto = "".join(c for c in texto if unicodedata.category(c) != "Mn")
    return " ".join(re.findall(r"[^\W_]+", texto))


def url_canonica(link):
    link = str(link or "").strip()
    if not link or re.search(r"[\s\\]|%(?![0-9a-fA-F]{2})", link):
        return None
    try:
        partes = urlsplit(link)
        host = partes.hostname
        porta = partes.port
        if partes.scheme not in {"http", "https"} or not host or partes.username is not None:
            return None
        if ":" in host:
            host = f"[{host}]"
        if porta is not None and porta != {"http": 80, "https": 443}[partes.scheme]:
            host = f"{host}:{porta}"
        query = [
            (nome, valor) for nome, valor in parse_qsl(
                partes.query, keep_blank_values=True, errors="strict"
            )
            if not nome.casefold().startswith("utm_") and nome.casefold() not in RASTREAMENTO
        ]
    except ValueError:
        return None
    # Fragmentos de roteamento podem apontar para vagas diferentes.
    fragmento = partes.fragment if (
        partes.fragment.startswith(("/", "!/"))
        or re.match(r"^(job|vacancy|position|vaga)[=/:_-]", partes.fragment, re.IGNORECASE)
    ) else ""
    return urlunsplit((
        partes.scheme, host, partes.path.rstrip("/"),
        urlencode(sorted(query, key=lambda par: par[0])), fragmento,
    ))


def _chave(tipo, *partes):
    return PREFIXO + tipo + ":" + json.dumps(partes, ensure_ascii=False, separators=(",", ":"))


def url_da_vaga(link):
    url = url_canonica(link)
    if url:
        partes = urlsplit(url)
        if partes.query or partes.fragment or partes.path.casefold() not in PAGINAS_GENERICAS:
            return url
    return None


def criar_chave_vaga(titulo, empresa, link="", *, descricao="", modalidade=""):
    url = url_da_vaga(link)
    titulo, empresa = normalizar_texto(titulo), normalizar_texto(empresa)
    if url:
        return _chave("url", url, titulo, empresa)
    descricao = " ".join(str(descricao or "").casefold().split())
    resumo = hashlib.sha256(descricao.encode("utf-8")).hexdigest() if descricao else ""
    return _chave("texto", titulo, empresa, resumo, normalizar_texto(modalidade))


def links_canonicos(vaga):
    return {
        canonica for link in (vaga.link, *getattr(vaga, "links_alternativos", ()))
        if (canonica := url_da_vaga(link))
    }


def chaves_vaga(vaga, fonte):
    titulo, empresa = normalizar_texto(vaga.titulo), normalizar_texto(vaga.empresa)
    chaves = {_chave("url", link, titulo, empresa) for link in links_canonicos(vaga)}
    identificador = getattr(vaga, "id_fonte", None)
    if isinstance(identificador, (str, int)) and not isinstance(identificador, bool):
        identificador = str(identificador).strip()
        if identificador:
            chaves.add(_chave("id", fonte.casefold(), identificador))
    if not chaves:
        chaves.add(criar_chave_vaga(
            vaga.titulo, vaga.empresa,
            descricao=vaga.descricao, modalidade=vaga.modelo_trabalho,
        ))
    return chaves


def mesma_vaga(esquerda, direita):
    return not esquerda.isdisjoint(direita) and not conflito_de_ids(esquerda, direita)


def conflito_de_ids(esquerda, direita):
    ids_esquerda = _ids_por_fonte(esquerda)
    ids_direita = _ids_por_fonte(direita)
    fontes_comuns = ids_esquerda.keys() & ids_direita.keys()
    return any(ids_esquerda[fonte] != ids_direita[fonte] for fonte in fontes_comuns)


def _ids_por_fonte(chaves):
    prefixo = PREFIXO + "id:"
    ids = {}
    for chave in chaves:
        if chave.startswith(prefixo):
            try:
                dados = json.loads(chave[len(prefixo):])
            except (TypeError, ValueError):
                continue
            if isinstance(dados, list) and len(dados) == 2 and all(isinstance(v, str) for v in dados):
                fonte, identificador = dados
                ids.setdefault(fonte, set()).add(identificador)
    return ids


def _urls_ambiguas(entradas):
    identificadores = {}
    for _, _, chaves in entradas:
        for fonte, ids in _ids_por_fonte(chaves).items():
            for chave in chaves:
                if chave.startswith(PREFIXO + "url:"):
                    identificadores.setdefault((chave, fonte), set()).update(ids)
    return {chave for (chave, _), ids in identificadores.items() if len(ids) > 1}


@dataclass
class GrupoIdentidade:
    fonte: str
    vaga: object
    chaves: set[str]
    principal: str
    ocorrencias: list
    marcacao_segura: bool = True


def grupos_por_identidade(vagas, *, compativel=None):
    grupos = []
    indice = {}
    entradas = [(fonte, vaga, chaves_vaga(vaga, fonte)) for fonte, vaga in vagas]
    ambiguas = _urls_ambiguas(entradas)
    # Identificadores de fonte resolvem conflitos antes de registros sem ID.
    for fonte, vaga, chaves in sorted(entradas, key=lambda e: not min(e[2]).startswith(PREFIXO + "id:")):
        principal = min(chaves)
        candidatos = {
            posicao for chave in chaves for posicao in indice.get(chave, ())
            if (chave not in ambiguas or grupos[posicao].principal == principal)
            and mesma_vaga(chaves, grupos[posicao].chaves)
            and (
                compativel is None or all(
                    compativel(vaga, outra, chaves & grupos[posicao].chaves)
                    for _, outra, _ in grupos[posicao].ocorrencias
                )
            )
        }
        exatos = {posicao for posicao in candidatos if grupos[posicao].principal == principal}
        candidatos = exatos or candidatos
        if len(candidatos) == 1:
            posicao = candidatos.pop()
            grupos[posicao].chaves.update(chaves)
        else:
            posicao = len(grupos)
            grupos.append(GrupoIdentidade(fonte, vaga, chaves.copy(), principal, []))
        grupos[posicao].ocorrencias.append((fonte, vaga, chaves))
        for chave in chaves:
            indice.setdefault(chave, set()).add(posicao)
    return grupos


def agrupar_vagas(vagas):
    return [
        (grupo.fonte, grupo.vaga, grupo.chaves, grupo.principal)
        for grupo in grupos_por_identidade(vagas)
    ]
