import os
import re
from urllib.parse import quote

from .source_http import opportunity, records


def buscar(options):
    country = options.get("country", "br")
    if not isinstance(country, str) or not re.fullmatch(r"[a-z]{2}", country):
        raise ValueError("País inválido para Jooble.")
    key = os.getenv("JOOBLE_API_KEY")
    if not key:
        raise ValueError("Configure a chave regional JOOBLE_API_KEY.")
    host = "jooble.org" if country == "us" else f"{country}.jooble.org"
    rows = records(f"https://{host}/api/{quote(key, safe='')}", "jobs", method="POST",
                   json={"keywords": options.get("keywords", "quality assurance"),
                         "location": options.get("location", "Brasil")})
    jobs = []
    for row in rows:
        job = opportunity(row.get("title"), row.get("company"), row.get("snippet"), row.get("link"),
                          identifier=row.get("id"),
                          metadata={"localizacao": row.get("location"), "pais": country.upper(), "atualizada_em": row.get("updated"), "salario": row.get("salary")})
        if job is not None:
            jobs.append(job)
    return jobs
