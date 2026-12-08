from .source_http import opportunity, records


def buscar(_options):
    rows = records("https://www.workingnomads.com/api/exposed_jobs/")
    jobs = []
    for r in rows:
        job = opportunity(r.get("title"), r.get("company_name"), r.get("description"), r.get("url"), identifier=r.get("id"), mode="Remoto",
                          metadata={"localizacao": r.get("location"), "publicada_em": r.get("pub_date"), "tecnologias": r.get("tags")})
        if job is not None:
            jobs.append(job)
    return jobs
