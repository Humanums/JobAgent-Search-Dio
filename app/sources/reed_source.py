"""Pesquisa Reed Jobseeker com uma chave concedida pela plataforma."""
import os
from datetime import datetime
from urllib.parse import urljoin

from .source_http import opportunity, records

BASE = "https://www.reed.co.uk"


def expiration(value):
    if isinstance(value, str):
        try:
            return datetime.strptime(value, "%d/%m/%Y").date().isoformat()
        except ValueError:
            return value
    return None


def buscar(options):
    key = os.getenv("REED_API_KEY")
    if not key:
        raise ValueError("Configure REED_API_KEY.")
    jobs = []
    for offset in range(0, 100, 50):
        rows = records(f"{BASE}/api/1.0/search", "results", auth=(key, ""),
                       params={"keywords": options.get("keywords", "quality assurance"),
                               "resultsToTake": 50, "resultsToSkip": offset})
        for row in rows:
            link = row.get("jobUrl")
            if not isinstance(link, str) or not link:
                continue
            salary = {field: row[field] for field in ("minimumSalary", "maximumSalary", "currency")
                      if row.get(field) is not None}
            job = opportunity(
                row.get("jobTitle"), row.get("employerName"), row.get("jobDescription"),
                urljoin(BASE, link), identifier=row.get("jobId"), expires=expiration(row.get("expirationDate")),
                metadata={"localizacao": row.get("locationName"), "pais": "GB", "salario": salary or None},
            )
            if job is not None:
                jobs.append(job)
        if len(rows) < 50:
            break
    return jobs
