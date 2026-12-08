from app.sources.source_http import note_received
"""Lê o mural público indicado pela página institucional da FIESC."""
import re
from html.parser import HTMLParser
from urllib.parse import urljoin

from .source_http import fetch, opportunity

BOARD = "https://fiesc.pandape.infojobs.com.br/"


class BoardParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.board_found = False
        self.postings = []
        self.path = None
        self.heading = False
        self.title = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get("id") == "VacancyList":
            self.board_found = True
        if tag == "a" and "card-vacancy" in attrs.get("class", "").split():
            path = attrs.get("href", "")
            if re.fullmatch(r"/Detail/[0-9]+", path):
                self.path, self.title = path, []
        if tag == "h3" and self.path:
            self.heading = True

    def handle_data(self, data):
        if self.heading:
            self.title.append(data)

    def handle_endtag(self, tag):
        if tag == "h3":
            self.heading = False
        elif tag == "a" and self.path:
            self.postings.append((self.path, "".join(self.title).strip()))
            self.path = None
            self.heading = False


def buscar(_options):
    parser = BoardParser()
    parser.feed(fetch(BOARD).decode("utf-8-sig", errors="replace"))
    if not parser.board_found:
        raise RuntimeError("A página pública da FIESC mudou de formato ou está indisponível.")
    jobs = []
    note_received(len(parser.postings))
    for path, title in parser.postings:
        job = opportunity(title, "", "", urljoin(BOARD, path), identifier=path.rsplit("/", 1)[1])
        if job is not None:
            jobs.append(job)
    return jobs
