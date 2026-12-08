import os

from .source_http import board_slug, opportunity, records, remote


def buscar(board, company, _options):
    slug = board_slug(board)
    token = os.getenv("GUPY_API_TOKEN")
    if not token:
        raise ValueError("Configure GUPY_API_TOKEN para a conta autorizada.")
    rows = records("https://api.gupy.io/api/v1/jobs", "results",
                   headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
                   params={"status": "published", "publicationType": "external", "perPage": 100,
                           "fields": "id,name,status,publicationType,description,responsibilities,prerequisites,isRemoteWork,addressCity,publishedAt"})
    jobs = []
    for row in rows:
        identifier = row.get("id")
        if (row.get("status") != "published" or row.get("publicationType") != "external"
                or not isinstance(identifier, int) or identifier <= 0):
            continue
        description = " ".join(row[field] for field in ("description", "responsibilities", "prerequisites")
                               if isinstance(row.get(field), str))
        application = f"https://{slug}.gupy.io/candidates/jobs/{identifier}/apply?jobBoardSource=gupy_public_page"
        job = opportunity(row.get("name"), company, description, application,
                          identifier=identifier, alternate=application,
                          mode=remote(row.get("isRemoteWork")),
                          metadata={"localizacao": row.get("addressCity"), "publicada_em": row.get("publishedAt")})
        if job is not None:
            jobs.append(job)
    return jobs
