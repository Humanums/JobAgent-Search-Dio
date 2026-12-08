"""Vagas que a empresa publica em seu quadro Pinpoint."""
from urllib.parse import urljoin

from .source_http import board_slug, opportunity, records


def buscar(board, company, _options):
    base = f"https://{board_slug(board)}.pinpointhq.com/"
    jobs = []
    for row in records(urljoin(base, "postings.json"), "data"):
        location = row.get("location")
        salary = None
        if row.get("compensation_visible") is True:
            fields = ("minimum", "maximum", "currency", "frequency")
            salary = {key: row[f"compensation_{key}"] for key in fields
                      if row.get(f"compensation_{key}") is not None}
        link = row.get("url") or row.get("path")
        if not isinstance(link, str) or not link:
            continue
        job = opportunity(
            row.get("title"), company, row.get("description"), urljoin(base, link),
            identifier=row.get("id"), mode=row.get("workplace_type_text"),
            expires=row.get("deadline_at"),
            metadata={"localizacao": location, "salario": salary,
                      "situacao": "publicada"},
        )
        if job is not None:
            jobs.append(job)
    return jobs
