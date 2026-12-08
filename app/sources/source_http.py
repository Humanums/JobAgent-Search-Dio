"""Transporte e conversão compartilhados pelos novos adaptadores."""
import json
import re
from html import unescape
from datetime import date, datetime, timezone
from contextvars import ContextVar
from urllib.parse import urlsplit

import requests

from app.jobs.job import Job

discarded = ContextVar("source_discarded", default=None)


def note_discard(reason):
    current = discarded.get()
    if current is not None:
        current[reason] += 1


MAX_BYTES = 8 * 1024 * 1024
received = ContextVar("source_received", default=None)


class SourceConnectionError(RuntimeError):
    """Falha no transporte ou status HTTP da fonte."""


def note_received(total):
    current = received.get()
    if current is not None:
        current.append(total)


def fetch(url, *, method="GET", **kwargs):
    try:
        with requests.request(method, url, timeout=(4, 12), stream=True,
                              allow_redirects=False, **kwargs) as response:
            if not 200 <= response.status_code < 300:
                raise SourceConnectionError(f"Fonte respondeu HTTP {response.status_code}.")
            body = bytearray()
            for block in response.iter_content(65536):
                body.extend(block)
                if len(body) > MAX_BYTES:
                    raise RuntimeError("Resposta da fonte excedeu o limite de tamanho.")
            return bytes(body)
    except requests.Timeout:
        raise SourceConnectionError("Tempo limite excedido ao consultar a fonte.") from None
    except requests.RequestException:
        # URLs de algumas APIs contêm credenciais nos parâmetros.
        raise SourceConnectionError("Falha de conexão com a fonte.") from None


def decode_json(url, **kwargs):
    try:
        return json.loads(fetch(url, **kwargs))
    except ValueError:
        raise RuntimeError("A fonte não retornou JSON válido.") from None


def object_response(url, **kwargs):
    data = decode_json(url, **kwargs)
    if not isinstance(data, dict):
        raise RuntimeError("A fonte não retornou o objeto esperado.")
    return data


def records(url, key=None, **kwargs):
    data = object_response(url, **kwargs) if key is not None else decode_json(url, **kwargs)
    rows = data.get(key) if key is not None else data
    if not isinstance(rows, list):
        raise RuntimeError("A resposta da fonte não contém a lista esperada.")
    note_received(len(rows))
    return [row for row in rows if isinstance(row, dict)]


def text(value):
    return unescape(re.sub(r"<[^>]+>", " ", value)).strip() if isinstance(value, str) else ""


def opportunity(title, company, description, link, *, identifier=None, mode="", alternate="", metadata=None, expires=None):
    if not isinstance(title, str) or not title.strip():
        note_discard("Título ausente")
        return None
    if not valid_link(link):
        note_discard("URL ausente ou inválida")
        return None
    if expired(expires):
        note_discard("Anúncio expirado")
        return None
    details = {key: value for key, value in (metadata or {}).items() if value is not None and value != ""}
    if valid_link(alternate):
        details.setdefault("url_candidatura", alternate)
    return Job(title.strip(), text(company) or "Empresa não informada", text(description),
               link.strip(), text(mode),
               id_fonte=str(identifier) if isinstance(identifier, (str, int)) and identifier != "" else None,
               links_alternativos=(alternate,) if valid_link(alternate) and alternate != link else (),
               metadados=details)


def valid_link(url):
    if not isinstance(url, str) or any(ord(char) < 32 for char in url):
        return False
    try:
        parts = urlsplit(url.strip())
        return parts.scheme in {"http", "https"} and bool(parts.hostname) and not (
            parts.username or parts.password
        )
    except ValueError:
        return False


def remote(flag):
    return "Remoto" if flag is True else ""


def board_slug(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", value):
        raise ValueError("Identificador de empresa inválido.")
    return value


def nested_name(value):
    return value.get("name", value.get("display_name", "")) if isinstance(value, dict) else ""


def expired(value):
    if not isinstance(value, str) or not value:
        return False
    try:
        if len(value) == 10:
            return date.fromisoformat(value) < datetime.now(timezone.utc).date()
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return False
    return parsed.tzinfo is not None and parsed <= datetime.now(timezone.utc)
