from .source_http import board_slug, opportunity, records, remote


def buscar(board, company, _options):
    slug = board_slug(board)
    rows = records(f"https://api.ashbyhq.com/posting-api/job-board/{slug}", "jobs")
    jobs = []
    for r in rows:
        if r.get("isListed") is False:
            continue
        job = opportunity(r.get("title"), company, r.get("descriptionPlain") or r.get("descriptionHtml"), r.get("jobUrl"), identifier=r.get("id"), mode=r.get("workplaceType") or remote(r.get("isRemote")), alternate=r.get("applyUrl"),
                          metadata={"localizacao": r.get("location"), "publicada_em": r.get("publishedAt"), "salario": r.get("compensation")})
        if job is not None:
            jobs.append(job)
    return jobs
