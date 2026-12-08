"""Catálogo de provedores e configuração local compartilhada."""
import json
import os
from functools import partial
from pathlib import Path

from . import (
    adzuna_source, arbeitnow_source, ashby_source, fiesc_source, greenhouse_source,
    gupy_source, jobicy_source, jooble_source, lever_source, remoteok_source,
    smartrecruiters_source, weworkremotely_source, workingnomads_source,
)
from .source_http import board_slug
from . import corporate_sources, pinpoint_source, reed_source
from app.services.json_storage import bloquear_json, gravar_json_atomico

LEGACY = {"remotive": "Remotive", "himalayas": "Himalayas"}
INACTIVE_CATALOG_STATES = {"externo", "sem_conector"}

DATA = Path(__file__).resolve().parents[2] / "data"

PROVIDERS = {
    "remoteok": ("Remote OK", remoteok_source.buscar),
    "jobicy": ("Jobicy", jobicy_source.buscar),
    "workingnomads": ("Working Nomads", workingnomads_source.buscar),
    "weworkremotely": ("We Work Remotely", weworkremotely_source.buscar),
    "arbeitnow": ("Arbeitnow", arbeitnow_source.buscar),
    "adzuna": ("Adzuna", adzuna_source.buscar),
    "jooble": ("Jooble", jooble_source.buscar),
    "fiesc": ("FIESC", fiesc_source.buscar),
    "reed": ("Reed", reed_source.buscar),
}
BOARDS = {
    "greenhouse": ("Greenhouse", greenhouse_source.buscar),
    "lever": ("Lever", lever_source.buscar),
    "ashby": ("Ashby", ashby_source.buscar),
    "smartrecruiters": ("SmartRecruiters", smartrecruiters_source.buscar),
    "gupy": ("Gupy", gupy_source.buscar),
    "workable": ("Workable", corporate_sources.workable),
    "recruitee": ("Recruitee", corporate_sources.recruitee),
    "personio": ("Personio", corporate_sources.personio),
    "bamboohr": ("BambooHR", corporate_sources.bamboohr),
    "teamtailor": ("Teamtailor", corporate_sources.teamtailor),
    "workday": ("Workday", corporate_sources.workday),
    "pinpoint": ("Pinpoint", pinpoint_source.buscar),
}


def read_catalog(root=None):
    root = DATA if root is None else root
    catalog = json.loads((root / "sources_catalog.json").read_text(encoding="utf-8"))
    if not isinstance(catalog, dict):
        raise ValueError("O catálogo contém uma fonte desconhecida.")
    if not all(isinstance(options, dict) and isinstance(options.get("enabled", False), bool)
               for options in catalog.values()):
        raise ValueError("As opções de fonte devem ser objetos com enabled booleano.")

    available = PROVIDERS.keys() | BOARDS.keys() | LEGACY.keys()
    if any(key not in available and row.get("availability") not in INACTIVE_CATALOG_STATES
           for key, row in catalog.items()):
        raise ValueError("Uma fonte sem conector está definida como consultável.")
    return catalog


def legacy_calls(calls):
    try:
        catalog = read_catalog()
    except (OSError, ValueError):
        return calls
    selected = selected_sources(catalog)
    enabled = {label for key, label in LEGACY.items() if key in selected and key in catalog}
    return [(label, fn) for label, fn in calls if label in enabled or label not in LEGACY.values()]


def can_enable(key, options):
    return key in (PROVIDERS.keys() | BOARDS.keys() | LEGACY.keys()) and (
        key != "arbeitnow" or options.get("commercial_authorized") is True
    )


def missing_credentials(options):
    return [name for name in options.get("credential_variables", ()) if not os.getenv(name)]


def selected_sources(catalog):
    explicit = {key.strip().lower() for key in os.getenv("JAS_SOURCES", "").split(",") if key.strip()}
    return explicit | {key for key, row in catalog.items() if row.get("enabled")}


class SourceUnavailable(ValueError):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def unavailable(status, message):
    raise SourceUnavailable(status, message)


def set_enabled(key, enabled):
    if not isinstance(enabled, bool):
        raise ValueError("A ativação deve ser booleana.")
    path = DATA / "sources_catalog.json"
    with bloquear_json(path):
        catalog = read_catalog()
        if key not in catalog or not can_enable(key, catalog[key]):
            raise ValueError("Esta fonte depende de autorização ou é de pesquisa externa.")
        catalog[key]["enabled"] = enabled
        gravar_json_atomico(path, catalog, indent=2)


def source_calls(data_dir=None):
    root = DATA if data_dir is None else data_dir
    catalog = read_catalog(root)
    enabled = selected_sources(catalog)
    calls = []
    registered = catalog.keys() & (PROVIDERS.keys() | BOARDS.keys() | LEGACY.keys())
    for key in sorted(enabled - registered):
        label = catalog.get(key, {}).get("name", f"JAS_SOURCES ({key})")
        calls.append((label, partial(unavailable, "SEM CONECTOR", "Fonte indisponível para coleta automática.")))

    enabled &= registered
    for key, (label, fetch) in PROVIDERS.items():
        if key not in enabled:
            continue
        options = catalog.get(key, {})
        credentials = missing_credentials(options)
        if not can_enable(key, options):
            search = partial(unavailable, "AGUARDANDO AUTORIZAÇÃO", "Registre a autorização comercial da fonte.")
        elif credentials:
            search = partial(unavailable, "AGUARDANDO CREDENCIAIS", ", ".join(credentials))
        else:
            search = partial(fetch, options)
        calls.append((label, search))

    if not enabled & BOARDS.keys():
        return calls

    settings = root / "company_boards.json"
    if not settings.is_file():
        settings = root / "company_boards" / "boards.json"
    try:
        items = json.loads(settings.read_text(encoding="utf-8-sig"))
        if not isinstance(items, list):
            raise ValueError
    except (OSError, ValueError):
        for provider in sorted(enabled & BOARDS.keys()):
            calls.append((BOARDS[provider][0], partial(
                unavailable, "FALHA DE CONFIGURAÇÃO", "Arquivo de murais ausente ou inválido."
            )))
        return calls

    seen = set()
    configured = set()
    gupy_count = sum(isinstance(item, dict) and item.get("provider") == "gupy"
                     and item.get("enabled", True) is True for item in items)
    for index, item in enumerate(items, 1):
        provider = item.get("provider") if isinstance(item, dict) else None
        if isinstance(provider, str) and provider in BOARDS and provider not in enabled:
            continue
        label = "Cadastro ATS"
        try:
            if not isinstance(provider, str) or provider not in BOARDS:
                raise ValueError("Provedor de mural inválido.")
            label, fetch = BOARDS[provider]
            active = item.get("enabled", True)
            if not isinstance(active, bool):
                raise ValueError("O campo enabled deve ser booleano.")
            if not active:
                continue
            slug = board_slug(item.get("board"))
            company = item.get("company")
            key = (provider, slug.casefold())
            if not isinstance(company, str) or not company.strip() or key in seen:
                raise ValueError("Empresa sem nome ou página duplicada.")
        except ValueError as error:
            calls.append((f"{label} (configuração #{index})", partial(
                unavailable, "FALHA DE CONFIGURAÇÃO", str(error)
            )))
            continue
        seen.add(key)
        configured.add(provider)
        options = dict(catalog.get(provider, {}))
        for field in ("authorized", "shard", "site"):
            if field in item:
                options[field] = item[field]
        search = partial(fetch, slug, company.strip(), options)
        if provider == "gupy" and gupy_count > 1:
            search = partial(unavailable, "FALHA DE CONFIGURAÇÃO", "O token Gupy atual exige um único mural.")
        elif provider == "workday" and item.get("authorized") is not True:
            search = partial(unavailable, "AGUARDANDO AUTORIZAÇÃO", "Registre a autorização deste mural Workday.")
        elif credentials := missing_credentials(options):
            search = partial(unavailable, "AGUARDANDO CREDENCIAIS", ", ".join(credentials))
        calls.append((f"{label} ({slug})", search))

    for provider, (label, _) in BOARDS.items():
        if provider in enabled and provider not in configured:
            calls.append((label, partial(unavailable, "AGUARDANDO MURAL", "Configure um mural empresarial ativo.")))
    return calls


def identifier_for(label):
    name = label.partition(" (")[0]
    if name == "Manual":
        return "manual"
    for key, legacy_name in LEGACY.items():
        if name == legacy_name:
            return key
    for key, (provider_name, _) in {**PROVIDERS, **BOARDS}.items():
        if name == provider_name:
            return key
    return None
