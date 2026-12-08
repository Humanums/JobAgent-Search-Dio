from app.sources.source_http import note_received
from xml.etree import ElementTree

from .source_http import fetch, opportunity


def buscar(_options):
    body = fetch("https://weworkremotely.com/remote-jobs.rss")
    if b"\0" in body or b"<!DOCTYPE" in body.upper() or b"<!ENTITY" in body.upper():
        raise RuntimeError("O RSS contém declarações não suportadas.")
    try:
        root = ElementTree.fromstring(body)
    except ElementTree.ParseError:
        raise RuntimeError("RSS inválido.") from None
    channel = root.find("channel")
    if channel is None:
        raise RuntimeError("A resposta não contém um canal RSS.")
    jobs = []
    note_received(len(channel.findall("item")))
    for item in channel.findall("item"):
        title = item.findtext("title", "")
        company = item.findtext("{*}company", "")
        if not company and ": " in title:
            company, title = title.split(": ", 1)
        job = opportunity(title, company, item.findtext("description"), item.findtext("link"),
                          identifier=item.findtext("guid"), mode="Remoto",
                          metadata={"localizacao": item.findtext("{*}region"), "publicada_em": item.findtext("pubDate"), "salario": item.findtext("{*}salary")})
        if job is not None:
            jobs.append(job)
    return jobs
