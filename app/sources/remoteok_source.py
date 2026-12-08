from .source_http import opportunity, records


def buscar(_options):
    rows = records("https://remoteok.com/api")
    jobs = []
    for r in rows:
        job = opportunity(r.get("position"), r.get("company"), r.get("description"), r.get("url"), identifier=r.get("id"), mode="Remoto", alternate=r.get("apply_url"),
                          metadata={"localizacao": r.get("location"), "publicada_em": r.get("date"),
                                    "tecnologias": r.get("tags"), "salario": {"min": r.get("salary_min"), "max": r.get("salary_max")} if r.get("salary_min") or r.get("salary_max") else None})
        if job is not None:
            jobs.append(job)
    return jobs
