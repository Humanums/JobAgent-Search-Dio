import os
import re

from .source_http import nested_name, opportunity, records


def buscar(options):
    country = options.get("country", "br")
    if not isinstance(country, str) or not re.fullmatch(r"[a-z]{2}", country):
        raise ValueError("País inválido para Adzuna.")
    app_id, app_key = os.getenv("ADZUNA_APP_ID"), os.getenv("ADZUNA_APP_KEY")
    if not app_id or not app_key:
        raise ValueError("Configure ADZUNA_APP_ID e ADZUNA_APP_KEY.")
    rows = records(f"https://api.adzuna.com/v1/api/jobs/{country}/search/1", "results",
                   params={"app_id": app_id, "app_key": app_key,
                           "what": options.get("keywords", "quality assurance"), "results_per_page": 50})
    jobs = []
    for row in rows:
        job = opportunity(row.get("title"), nested_name(row.get("company")), row.get("description"),
                          row.get("redirect_url"), identifier=row.get("id"),
                          metadata={"localizacao": row.get("location"), "pais": country.upper(), "publicada_em": row.get("created"),
                                    "salario": {"min": row.get("salary_min"), "max": row.get("salary_max"), "estimado": row.get("salary_is_predicted")} if row.get("salary_min") or row.get("salary_max") else None})
        if job is not None:
            jobs.append(job)
    return jobs
