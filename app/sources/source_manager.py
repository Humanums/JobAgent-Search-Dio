"""Executa as fontes sem acoplar a coleta ao matcher nem à interface."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from datetime import datetime, timezone

from app.services.json_storage import bloquear_json, gravar_json_atomico, ler_json
from requests import RequestException
from .source_http import SourceConnectionError, discarded, received
from .source_registry import SourceUnavailable, identifier_for, legacy_calls, source_calls

MAX_HISTORY = 30


def collect_sources(legacy, validate, *, metrics=None, require_origin=False):
    errors = []
    statuses = {}
    counts = {}
    try:
        additional = source_calls()
    except (OSError, ValueError):
        additional = []
        statuses["Catálogo de fontes"] = "ERRO"
        errors.append({"fonte": "Catálogo de fontes", "mensagem": "Revise o catálogo e a configuração das empresas."})

    def fetch(entry):
        name, search = entry
        raw = []
        marker = received.set(raw)
        reasons = Counter()
        discard_marker = discarded.set(reasons)
        blocked = None
        checked = []
        error = None
        connection_error = False
        try:
            vacancies = search()
            if not isinstance(vacancies, list):
                raise ValueError("Resposta da fonte não é uma lista.")
            if require_origin and identifier_for(name) is None:
                reasons["Origem sem identificador no registro"] += len(vacancies)
                vacancies = []
            for job in vacancies:
                try:
                    checked.append(validate(job))
                except (TypeError, ValueError) as exc:
                    reasons[str(exc) or "Registro inválido"] += 1
            total = sum(raw) if raw else len(vacancies)
        except SourceUnavailable as exc:
            blocked, error, total = exc.status, str(exc), 0
        except Exception as exc:
            total, checked, error = sum(raw), [], str(exc)
            connection_error = isinstance(exc, SourceConnectionError) or isinstance(exc.__cause__, RequestException)
        finally:
            received.reset(marker)
            discarded.reset(discard_marker)
        total = max(total, len(checked) + sum(reasons.values()))
        remaining = total - len(checked) - sum(reasons.values())
        if remaining:
            reasons["Consulta interrompida" if error else "Registro ignorado pelo conector"] += remaining
        return (name, checked, error, total, datetime.now(timezone.utc).isoformat(),
                connection_error, blocked, dict(reasons))

    jobs = []
    with ThreadPoolExecutor(max_workers=6) as executor:
        for name, vacancies, error, total, queried, connection_error, blocked, reasons in executor.map(fetch, [*legacy_calls(legacy), *additional]):
            counts[name] = len(vacancies)
            statuses[name] = blocked or ("OK" if error is None else "ERRO")
            if metrics is not None:
                metrics[name] = {"recebidas": total, "validas": len(vacancies), "unicas": 0,
                                 "last_query": queried, "last_result": statuses[name], "error_message": error,
                                 "connection_error": connection_error, "consultada": blocked is None,
                                 "descartadas": total - len(vacancies), "motivos_descarte": reasons,
                                 "compativeis": 0}
            if error is not None:
                errors.append({"fonte": name, "mensagem": error})
            jobs.extend((name, job) for job in vacancies)
    return jobs, errors, statuses, counts


def load_runtime(path):
    try:
        data = ler_json(path)
    except FileNotFoundError:
        return {}
    if not isinstance(data, dict):
        raise ValueError("Arquivo de estado de fontes inválido.")
    return data


def record_runtime(path, metrics):
    if not metrics:
        return
    with bloquear_json(path):
        state = load_runtime(path)
        for name, report in metrics.items():
            previous = state.get(name)
            previous = previous if isinstance(previous, dict) else {}
            old_history = previous.get("history", [])
            history = {
                item["last_query"]: item for item in old_history
                if isinstance(item, dict) and isinstance(item.get("last_query"), str)
            } if isinstance(old_history, list) else {}
            if isinstance(previous.get("last_query"), str):
                history.setdefault(previous["last_query"], {key: value for key, value in previous.items() if key != "history"})
            history[report["last_query"]] = report
            recent = [history[key] for key in sorted(history, reverse=True)[:MAX_HISTORY]]
            state[name] = {**recent[0], "history": recent}
        gravar_json_atomico(path, state, indent=2)
