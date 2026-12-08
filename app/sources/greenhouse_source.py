from .source_http import board_slug, opportunity, records


def buscar(board, company, _options):
    slug = board_slug(board)
    rows = records(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs", "jobs", params={"content": "true"})
    jobs = []
    for r in rows:
        job = opportunity(r.get("title"), company, r.get("content"), r.get("absolute_url"), identifier=r.get("id"), expires=r.get("application_deadline"),
                          metadata={"localizacao": r.get("location"), "publicada_em": r.get("first_published")})
        if job is not None:
            jobs.append(job)
    return jobs
