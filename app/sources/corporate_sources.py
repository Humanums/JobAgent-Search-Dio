"""Conectores para murais corporativos por identificador."""
import re
from urllib.parse import quote
from xml.etree import ElementTree

from .source_http import board_slug, fetch, note_received, opportunity, records, remote


def _public_xml(url):
    data = fetch(url)
    if b"\0" in data or b"<!DOCTYPE" in data.upper() or b"<!ENTITY" in data.upper():
        raise RuntimeError("O feed contém declarações XML não suportadas.")
    try:
        return ElementTree.fromstring(data)
    except ElementTree.ParseError:
        raise RuntimeError("Feed XML inválido.") from None


def workable(board, company, _options):
    slug = board_slug(board)
    rows = records(f"https://apply.workable.com/api/v1/widget/accounts/{slug}", "jobs", params={"details": "true"})
    return [job for row in rows if (job := opportunity(
        row.get("title"), company, row.get("description"), row.get("url"),
        identifier=row.get("shortcode"), mode=remote(row.get("telecommuting")),
        alternate=row.get("application_url"),
        metadata={"localizacao": row.get("location") or row.get("city"), "pais": row.get("country"),
                  "publicada_em": row.get("published_on")},
    )) is not None]


def recruitee(board, company, _options):
    slug = board_slug(board)
    rows = records(f"https://{slug}.recruitee.com/api/offers/", "offers")
    return [job for row in rows if (job := opportunity(
        row.get("title"), company, row.get("description"), row.get("careers_url"),
        identifier=row.get("id"), alternate=row.get("careers_apply_url"),
        mode="Híbrido" if row.get("hybrid") is True else remote(row.get("remote")),
        metadata={"localizacao": row.get("location") or row.get("city"), "pais": row.get("country_code"),
                  "publicada_em": row.get("published_at"), "salario": row.get("salary")},
    )) is not None]


def personio(board, company, _options):
    slug = board_slug(board)
    base = f"https://{slug}.jobs.personio.de"
    feed = _public_xml(f"{base}/xml")
    if feed.tag != "workzag-jobs":
        raise RuntimeError("O feed não contém vagas Personio.")
    jobs = []
    note_received(len(feed.findall("position")))
    for row in feed.findall("position"):
        identifier = row.findtext("id", "")
        if not identifier.isdecimal():
            continue
        description = " ".join(e.findtext("value", "") for e in row.findall("jobDescriptions/jobDescription"))
        job = opportunity(row.findtext("name"), company, description, f"{base}/job/{identifier}",
                          identifier=identifier, metadata={"localizacao": row.findtext("office"),
                                                          "publicada_em": row.findtext("createdAt")})
        if job is not None:
            jobs.append(job)
    return jobs


def bamboohr(board, company, _options):
    slug = board_slug(board)
    base = f"https://{slug}.bamboohr.com"
    rows = records(f"{base}/careers/list", "result")
    jobs = []
    for row in rows:
        if row.get("status") not in (None, "Open"):
            continue
        identifier = str(row.get("id", ""))
        if not identifier.isdecimal():
            continue
        job = opportunity(row.get("jobOpeningName"), company, "", f"{base}/careers/{identifier}",
                          identifier=identifier, mode=remote(row.get("isRemote")),
                          metadata={"localizacao": row.get("location"),
                                                          "publicada_em": row.get("datePosted")})
        if job is not None:
            jobs.append(job)
    return jobs


def teamtailor(board, company, _options):
    slug = board_slug(board)
    channel = _public_xml(f"https://{slug}.teamtailor.com/jobs.rss").find("channel")
    if channel is None:
        raise RuntimeError("O feed não contém um canal RSS.")
    note_received(len(channel.findall("item")))
    return [job for row in channel.findall("item") if (job := opportunity(
        row.findtext("title"), company, row.findtext("description"), row.findtext("link"),
        identifier=row.findtext("guid"),
        metadata={"localizacao": row.findtext("{*}location"), "publicada_em": row.findtext("pubDate")},
    )) is not None]


def workday(board, company, options):
    slug = board_slug(board)
    if options.get("authorized") is not True:
        raise ValueError("Registre a autorização específica da empresa para consultar Workday.")
    shard = options.get("shard", "")
    if not isinstance(shard, str) or not re.fullmatch(r"wd[0-9]+", shard):
        raise ValueError("Configure o shard Workday, por exemplo wd1.")
    site = board_slug(options.get("site"))
    base = f"https://{slug}.{shard}.myworkdayjobs.com"
    jobs = []
    for offset in range(0, 60, 20):
        rows = records(f"{base}/wday/cxs/{slug}/{site}/jobs", "jobPostings", method="POST",
                       json={"limit": 20, "offset": offset, "appliedFacets": {}, "searchText": ""})
        for row in rows:
            path = row.get("externalPath")
            if not isinstance(path, str) or not path.startswith("/job/"):
                continue
            job = opportunity(row.get("title"), company, "", f"{base}/{site}{quote(path, safe='/-%_')}",
                              identifier=path, metadata={"localizacao": row.get("locationsText"),
                                                         "publicada_em": row.get("postedOn")})
            if job is not None:
                jobs.append(job)
        if len(rows) < 20:
            break
    return jobs
