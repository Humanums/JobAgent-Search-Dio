from app.sources.source_http import note_discard, note_received

import re
import unicodedata

import requests

from app.jobs.identity import url_canonica
from app.jobs.job import Job


API_URL = "https://himalayas.app/jobs/api/search"
REQUEST_TIMEOUT = 15

PARAMETROS = {
    "q": "qa engineer",
    "country": "BR",
    "sort": "recent"
}

TERMOS_QA = (
    "quality assurance",
    "qa automation",
    "qa engineer",
    "qa analyst",
    "qa tester",
    "software tester",
    "software test engineer",
    "software testing",
    "test automation",
    "automation testing",
    "test engineer",
    "agile tester",
    "analista de qa",
    "analista de testes",
    "analista de qualidade de software",
    "automatizacao de testes",
    "engenheiro de testes",
    "engenharia de testes",
    "software engineer in test",
    "sdet",
)


def normalizar_texto(texto: str) -> str:

    texto = unicodedata.normalize(
        "NFD",
        str(texto).casefold()
    )

    texto = "".join(
        caractere
        for caractere in texto
        if unicodedata.category(caractere) != "Mn"
    )

    return re.sub(r"[^a-z0-9]+", " ", texto).strip()


def _obter_jobs() -> list:

    try:
        resposta = requests.get(
            API_URL,
            params=PARAMETROS,
            timeout=REQUEST_TIMEOUT,
            headers={
                "Accept": "application/json",
                "User-Agent": "JobAgent-DIO/1.0"
            }
        )

        resposta.raise_for_status()
        dados = resposta.json()

    except (requests.RequestException, ValueError) as erro:
        raise RuntimeError(
            f"Falha ao consultar Himalayas: {erro}"
        ) from erro

    if not isinstance(dados, dict):
        raise RuntimeError(
            "Resposta Himalayas em formato inválido."
        )

    jobs = dados.get("jobs")

    if not isinstance(jobs, list):
        raise RuntimeError(
            "A resposta não contém uma lista válida de vagas."
        )

    note_received(len(jobs))
    return jobs


def _vaga_relacionada_qa(item: dict) -> bool:

    titulo = item.get("title") or ""

    categorias = item.get("categories") or []
    tags = item.get("tags") or []

    if isinstance(categorias, str):
        categorias = [categorias]

    if isinstance(tags, str):
        tags = [tags]

    if not isinstance(categorias, list):
        categorias = []

    if not isinstance(tags, list):
        tags = []

    campos = [
        titulo,
        *categorias,
        *tags
    ]

    conteudo = normalizar_texto(" ".join(
        str(campo) for campo in campos
    ))

    return any(
        termo in conteudo
        for termo in TERMOS_QA
    )


def buscar_vagas_himalayas() -> list[Job]:

    itens = _obter_jobs()
    vagas = []

    for item in itens:

        if not isinstance(item, dict):
            note_discard("Registro inválido")
            continue

        titulo = str(
            item.get("title") or ""
        ).strip()

        if not titulo:
            note_discard("Título ausente")
            continue

        if not _vaga_relacionada_qa(item):
            note_discard("Sem termos de QA no conector")
            continue

        links = [
            str(item[campo]).strip() for campo in ("applicationLink", "url")
            if item.get(campo)
        ]
        link = next((valor for valor in links if url_canonica(valor)), "")

        empresa = str(
            item.get("companyName") or
            "Empresa não informada"
        ).strip()

        descricao = str(
            item.get("description") or ""
        ).strip()

        vaga = Job(
            titulo=titulo,
            empresa=empresa,
            descricao=descricao,
            link=link,
            modelo_trabalho="remoto",
            id_fonte=item.get("id") or item.get("guid"),
            links_alternativos=tuple(valor for valor in links if valor != link),
                metadados={key: value for key, value in {
                    "localizacao": item.get("locationRestrictions"),
                    "url_original": item.get("applicationLink") or item.get("url"),
                    "publicada_em": item.get("pubDate"),
                    "tecnologias": item.get("categories"),
                    "salario": {key: item[key] for key in ("minSalary", "maxSalary", "currency") if item.get(key)} or None,
                }.items() if value},
        )

        vagas.append(vaga)

    return vagas
