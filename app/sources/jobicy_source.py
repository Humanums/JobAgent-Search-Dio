from .source_http import opportunity, records


def buscar(_options):
    rows = records("https://jobicy.com/api/jobs", "jobs", params={"count": 50})
    jobs = []
    for r in rows:
        job = opportunity(r.get("jobTitle"), r.get("companyName"), r.get("jobDescription"), r.get("url"), identifier=r.get("id"), mode="Remoto", expires=r.get("expiryDate"),
                          metadata={"localizacao": r.get("jobGeo"), "publicada_em": r.get("pubDate"),
                                    "salario": {key: r[key] for key in ("salaryMin", "salaryMax", "salaryCurrency", "salaryPeriod") if key in r} or None})
        if job is not None:
            jobs.append(job)
    return jobs
