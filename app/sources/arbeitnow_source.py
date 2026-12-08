from .source_http import opportunity, records, remote


def buscar(_options):
    rows = records("https://www.arbeitnow.com/api/job-board-api", "data")
    jobs = []
    for r in rows:
        job = opportunity(r.get("title"), r.get("company_name"), r.get("description"), r.get("url"), identifier=r.get("slug"), mode=remote(r.get("remote")),
                          metadata={"localizacao": r.get("location"), "publicada_em": r.get("created_at"), "tecnologias": r.get("tags")})
        if job is not None:
            jobs.append(job)
    return jobs
