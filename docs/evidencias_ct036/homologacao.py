"""Executa a homologação local com uma leitura por fonte e o mesmo lote no Web e CLI."""
import contextlib
import io
import json
import os
import tempfile
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from app import main
from app.jobs.job import Job
from app.sources.source_registry import SourceUnavailable
from app.services import job_pipeline
from app.sources import source_manager, source_registry
from app.sources.source_http import SourceConnectionError, discarded, received

PROFILE = {
    "cargo_alvo": ["QA Automation Engineer", "QA Engineer", "Software Tester", "QA Analyst",
                   "Senior QA Engineer", "Analista de Testes", "Analista de Qualidade de Software"],
    "tecnologias": ["Cypress", "Playwright", "Selenium", "JavaScript", "TypeScript",
                    "Python", "SQL", "API Testing", "Postman"],
    "modelo_trabalho": "Remoto",
    "pais": "Brasil",
    "busca_estrita": True,
}


def capture(search):
    counts, reasons = [], Counter()
    count_token = received.set(counts)
    reason_token = discarded.set(reasons)
    try:
        jobs, error = search(), None
    except Exception as exc:
        jobs, error = [], exc
    finally:
        received.reset(count_token)
        discarded.reset(reason_token)

    payload = {"jobs": [vars(job) for job in jobs], "counts": counts, "reasons": reasons,
               "error": str(error) if error else None,
               "connection_error": isinstance(error, SourceConnectionError),
               "blocked": error.status if isinstance(error, SourceUnavailable) else None}
    return payload


def replay(payload):
    def search():
        received.get().extend(payload["counts"])
        discarded.get().update(payload["reasons"])
        if payload["blocked"]:
            raise SourceUnavailable(payload["blocked"], payload["error"])
        if payload["error"]:
            error_type = SourceConnectionError if payload.get("connection_error") else RuntimeError
            raise error_type(payload["error"])
        return [Job(**job) for job in payload["jobs"]]

    return search


def run():
    evidence = Path(os.environ.get("CT036_EVIDENCE", "docs/evidencias_ct036"))
    evidence.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("JAS_SOURCES", "remoteok,jobicy,workingnomads,weworkremotely,fiesc,reed,arbeitnow")
    catalog = source_registry.read_catalog()
    legacy = source_registry.legacy_calls([
        ("Remotive", job_pipeline.buscar_vagas), ("Himalayas", job_pipeline.buscar_vagas_himalayas),
    ])
    cache = Path(os.environ.get("CT036_SNAPSHOT", evidence / "lote.json"))
    if cache.exists():
        payloads = json.loads(cache.read_text(encoding="utf-8"))
    else:
        payloads = {name: capture(search) for name, search in [*legacy, *source_registry.source_calls()]}
        cache.write_text(json.dumps(payloads, ensure_ascii=False), encoding="utf-8")
    individual = {name: replay(data) for name, data in payloads.items()}
    with tempfile.TemporaryDirectory(dir=evidence) as temp:
        location = Path(temp)
        (location / "profile.json").write_text(json.dumps(PROFILE), encoding="utf-8")
        (location / "technologies.json").write_bytes(job_pipeline.TECHNOLOGIES_PATH.read_bytes())
        with (
            patch.object(source_manager, "source_calls", return_value=[
                (name, search) for name, search in individual.items() if name not in dict(legacy)
            ]),
            patch.object(job_pipeline, "buscar_vagas", individual.get("Remotive")),
            patch.object(job_pipeline, "buscar_vagas_himalayas", individual.get("Himalayas")),
            patch.object(job_pipeline, "PROFILE_PATH", location / "profile.json"),
            patch.object(main, "DATA_DIR", location),
            patch.object(job_pipeline, "carregar_vagas_manuais", return_value=[]),
            patch("builtins.input", return_value="N"),
            contextlib.redirect_stdout(io.StringIO()) as terminal,
        ):
            integral = job_pipeline.executar_pipeline(perfil={**PROFILE, "busca_estrita": False}, vagas_manuais=[],
                                                       historico_path=location / "lote_integral.json")
            result = job_pipeline.executar_pipeline(
                perfil=PROFILE, vagas_manuais=[], historico_path=location / "historico_vagas.json"
            )
            with patch("app.services.job_pipeline.executar_pipeline", side_effect=lambda **options:
                       original_pipeline(**options, historico_path=location / "historico_web.json")):
                web = AppTest.from_file(str(Path("app/web.py").resolve()), default_timeout=30).run()
                next(button for button in web.button if "Buscar oportunidades" in button.label).click().run()
            assert not web.exception, web.exception
            main.main()
        cli = json.loads((location / "resultados.json").read_text(encoding="utf-8"))
        web_result = web.session_state["resultado_pipeline"]
        web_rows = web_result["resultados"]
        assert {row["chave"] for row in cli} == {
            row["chave"] for row in web_rows if row["compatibilidade_geral"] >= 60
        }
        comparisons = ("consultada", "recebidas", "validas", "descartadas", "motivos_descarte", "unicas", "compativeis", "last_result", "fora_do_escopo")
        cli_state = json.loads((location / "sources_runtime.json").read_text(encoding="utf-8"))
        assert {
            name: [report.get(key) for key in comparisons] for name, report in cli_state.items()
        } == {
            name: [report.get(key) for key in comparisons] for name, report in web_result["metricas_fontes"].items()
        }
        for cli_row in cli:
            web_row = next(row for row in web_rows if row["chave"] == cli_row["chave"])
            assert cli_row["compatibilidade_geral"] == web_row["compatibilidade_geral"]
            assert {(entry["source_id"], entry["url_original"]) for entry in cli_row["origens"]} == {
                (entry["source_id"], entry["url_original"]) for entry in web_row["origens"]
            }
        (evidence / "cli.txt").write_text(terminal.getvalue(), encoding="utf-8")
        tables = [element.value for element in web.dataframe]
        dashboard = [table.astype(object).where(table.notna(), None).to_dict(orient="records") for table in tables
                     if "Recebidas" in table or "URL original" in table]
        (evidence / "dashboard.json").write_text(
            json.dumps(dashboard, ensure_ascii=False, indent=2, default=str, allow_nan=False), encoding="utf-8"
        )
    report = {
        "perfil": PROFILE,
        "habilitadas_catalogo": sorted(key for key, row in catalog.items() if row.get("enabled")),
        "selecionadas": sorted(source_registry.selected_sources(catalog)),
        "metricas": result["metricas_fontes"],
        "resumo": result["resumo"],
        "comparacao_web_cli": {"mesmas_metricas": True, "mesmas_vagas_score_e_links_a_60": True, "exportadas": len(cli)},
        "oportunidades_no_escopo": [row["chave"] for row in result["resultados"]],
        "oportunidades": [
            {"id": row["chave"], "score": row["compatibilidade_geral"],
             "origens": [{key: value for key, value in entry.items() if key in {
                 "source_id", "fonte", "id_original", "cargo", "empresa", "empresa_recrutadora", "pais",
                 "localizacao", "modalidade", "publicada_em", "coletada_em", "url_original", "url_candidatura"
             }} for entry in row["origens"]]}
            for row in integral["resultados"]
        ],
    }
    (evidence / "coleta.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"metricas": report["metricas"], "resumo": report["resumo"]}, ensure_ascii=True))


original_pipeline = job_pipeline.executar_pipeline

if __name__ == "__main__":
    run()
