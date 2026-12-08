from app.sources.source_http import note_discard, note_received

import requests

from app.jobs.job import Job


API_URL = "https://remotive.com/api/remote-jobs"
REQUEST_TIMEOUT = 15

TERMOS_QA = (
    "quality assurance",
    "qa automation",
    "qa engineer",
    "quality engineer",
    "software tester",
    "test automation",
    "test engineer",
    "analista de testes",
    "analista de qualidade de software",
    "qa analyst",
    "qa tester",
    "automation tester",
    "test analyst",
    "quality analyst",
    "software testing",
    "automação de testes",
    "engenheiro de testes",
)


def _consultar_api():
    try:
        resposta = requests.get(
            API_URL,
            timeout=REQUEST_TIMEOUT,
            headers={"Accept": "application/json"}
        )

        resposta.raise_for_status()
        dados = resposta.json()

    except (requests.RequestException, ValueError) as erro:
        raise RuntimeError(
            f"Erro ao consultar Remotive: {erro}"
        ) from erro

    if not isinstance(dados, dict):
        raise RuntimeError("Resposta inválida da API.")

    jobs = dados.get("jobs")

    if not isinstance(jobs, list):
        raise RuntimeError("Lista de vagas inválida.")

    note_received(len(jobs))
    return jobs


def testar_api():
    return len(_consultar_api())


def buscar_vagas():

    itens = _consultar_api()
    vagas = []

    for item in itens:

        if not isinstance(item, dict):
            note_discard("Registro inválido")
            continue

        titulo = str(item.get("title") or "").strip()

        if not titulo:
            note_discard("Título ausente")
            continue

        categoria = str(item.get("category") or "")
        tags = item.get("tags") or []

        if not isinstance(tags, list):
            tags = []

        conteudo = " ".join([
            titulo,
            categoria,
            *[str(tag) for tag in tags]
        ]).casefold()

        if not any(
            termo in conteudo
            for termo in TERMOS_QA
        ):
            note_discard("Sem termos de QA no conector")
            continue

        link = str(item.get("url") or "").strip()

        vaga = Job(
            titulo=titulo,
            empresa=str(
                item.get("company_name") or
                "Empresa não informada"
            ).strip(),
            descricao=str(
                item.get("description") or ""
            ),
            link=link,
            modelo_trabalho="remoto",
            id_fonte=item.get("id"),
                metadados={key: value for key, value in {
                    "localizacao": item.get("candidate_required_location"),
                    "publicada_em": item.get("publication_date"),
                    "tecnologias": item.get("tags"), "salario": item.get("salary"),
                }.items() if value},
        )

        vagas.append(vaga)

    return vagas
