from concurrent.futures import ThreadPoolExecutor

from .source_http import board_slug, object_response, opportunity, records, remote, text


def buscar(board, company, _options):
    slug = board_slug(board)
    base = f"https://api.smartrecruiters.com/v1/companies/{slug}/postings"
    rows = records(base, "content", params={"limit": 10})

    def detail(row):
        identifier = board_slug(row.get("id"))
        data = object_response(f"{base}/{identifier}")
        if data.get("active") is False or data.get("visibility") == "INTERNAL":
            return None
        location = data.get("location")
        ad = data.get("jobAd")
        sections = ad.get("sections", {}) if isinstance(ad, dict) else {}
        description = " ".join(text(section.get("text")) for section in sections.values()
                               if isinstance(section, dict)) if isinstance(sections, dict) else ""
        return opportunity(data.get("name"), company, description, data.get("postingUrl"),
                           identifier=identifier,
                           mode=remote(location.get("remote")) if isinstance(location, dict) else "",
                           alternate=data.get("applyUrl"),
                           metadata={"localizacao": location, "publicada_em": data.get("releasedDate")})

    with ThreadPoolExecutor(max_workers=3) as executor:
        return [job for job in executor.map(detail, rows) if job is not None]
