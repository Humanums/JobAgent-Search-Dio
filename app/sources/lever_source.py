from .source_http import board_slug, opportunity, records


def buscar(board, company, _options):
    slug = board_slug(board)
    rows = records(f"https://api.lever.co/v0/postings/{slug}", params={"mode": "json"})
    jobs = []
    for r in rows:
        job = opportunity(r.get("text"), company, r.get("descriptionPlain") or r.get("description"), r.get("hostedUrl"), identifier=r.get("id"), mode=r.get("workplaceType"), alternate=r.get("applyUrl"),
                          metadata={"localizacao": r.get("categories"), "pais": r.get("country"), "publicada_em": r.get("createdAt"), "salario": r.get("salaryRange")})
        if job is not None:
            jobs.append(job)
    return jobs
