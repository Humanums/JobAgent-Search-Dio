import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import requests

from app.jobs.job import Job
from app.services import job_pipeline
from app.sources import fiesc_source, gupy_source, source_http, source_manager, source_registry
from app.sources import smartrecruiters_source, weworkremotely_source


class SourceManagerTests(unittest.TestCase):
    def test_no_new_network_calls_without_opt_in(self):
        with patch.dict("os.environ", {"JAS_SOURCES": ""}):
            for _, search in source_registry.source_calls():
                with self.assertRaises(source_registry.SourceUnavailable):
                    search()

    def test_distinct_company_identifiers_and_explicit_source_activation(self):
        with tempfile.TemporaryDirectory() as folder:
            data = Path(folder)
            (data / "company_boards").mkdir()
            (data / "sources_catalog.json").write_text('{"lever": {"enabled": false}}', encoding="utf-8")
            boards = [{"provider": "lever", "board": key, "company": key.upper()}
                      for key in ("first", "second")]
            (data / "company_boards/boards.json").write_text(json.dumps(boards), encoding="utf-8")
            with patch.dict("os.environ", {"JAS_SOURCES": "lever"}):
                names = [name for name, _ in source_registry.source_calls(data)]
            self.assertEqual(names, ["Lever (first)", "Lever (second)"])

    def test_empty_success_and_failed_source_are_distinct(self):
        def blocked():
            raise RuntimeError("HTTP 429")
        with patch.object(source_manager, "source_calls", return_value=[]):
            jobs, errors, statuses, counts = source_manager.collect_sources(
                [("Falhou", blocked), ("Vazia", list),
                 ("Disponível", lambda: [Job("QA", "Exemplo", "", "https://example.test/vaga")])],
                job_pipeline.validar_vaga,
            )
        self.assertEqual([name for name, _ in jobs], ["Disponível"])
        self.assertEqual(statuses, {"Falhou": "ERRO", "Vazia": "OK", "Disponível": "OK"})
        self.assertEqual(counts, {"Falhou": 0, "Vazia": 0, "Disponível": 1})
        self.assertEqual(errors, [{"fonte": "Falhou", "mensagem": "HTTP 429"}])

    def test_invalid_catalog_keeps_legacy_sources(self):
        with patch.object(source_manager, "source_calls", side_effect=ValueError("privado")):
            _, errors, statuses, _ = source_manager.collect_sources(
                [("Remotive", list)], job_pipeline.validar_vaga
            )
        self.assertEqual(statuses, {"Catálogo de fontes": "ERRO", "Remotive": "OK"})
        self.assertNotIn("privado", str(errors))

    def test_source_transport_never_exposes_secret_url_on_failure(self):
        with patch.object(source_http.requests, "request", side_effect=requests.ConnectionError("token=privado")):
            with self.assertRaisesRegex(RuntimeError, "^Falha de conexão com a fonte"):
                source_http.fetch("https://example.test/?token=privado")

    def test_rss_parses_jobs_and_rejects_entity_declarations(self):
        rss = b"<rss><channel><item><title>Acme: QA</title><link>https://example.test/qa</link><guid>42</guid></item></channel></rss>"
        with patch.object(weworkremotely_source, "fetch", return_value=rss):
            job, = weworkremotely_source.buscar({})
        self.assertEqual((job.empresa, job.titulo, job.id_fonte, job.modelo_trabalho), ("Acme", "QA", "42", "Remoto"))
        with patch.object(weworkremotely_source, "fetch", return_value=b"<!DOCTYPE rss><rss/>"):
            with self.assertRaises(RuntimeError):
                weworkremotely_source.buscar({})

    def test_fiesc_maps_only_posting_cards_on_public_board(self):
        page = b'<div id="VacancyList"><a class="card-vacancy" href="/Detail/42"><h3>Analista QA</h3></a><a href="/OpenDocument/privacy.pdf">PDF</a></div>'
        with patch.object(fiesc_source, "fetch", return_value=page):
            job, = fiesc_source.buscar({})
        self.assertEqual(job.link, "https://fiesc.pandape.infojobs.com.br/Detail/42")
        self.assertEqual(job.titulo, "Analista QA")
        with patch.object(fiesc_source, "fetch", return_value=b"<html>Blocked</html>"):
            with self.assertRaises(RuntimeError):
                fiesc_source.buscar({})

    def test_gupy_only_published_external_jobs_are_mapped(self):
        published = {"status": "published", "publicationType": "external", "id": 42, "name": "QA"}
        rows = [published, {**published, "publicationType": "internal"}, {**published, "status": "draft"}]
        with (patch.dict("os.environ", {"GUPY_API_TOKEN": "test-token"}),
              patch.object(gupy_source, "records", return_value=rows)):
            job, = gupy_source.buscar("acme", "Acme", {})
        self.assertEqual(job.id_fonte, "42")
        self.assertIn("acme.gupy.io/candidates/jobs/42/apply", job.link)

    def test_smartrecruiters_uses_posting_url_and_detail_description(self):
        detail = {"name": "QA", "postingUrl": "https://example.test/qa-apply",
                  "jobAd": {"sections": {"qualifications": {"text": "<p>Python</p>"}}}}
        with (patch.object(smartrecruiters_source, "records", return_value=[{"id": "42"}]),
              patch.object(smartrecruiters_source, "object_response", return_value=detail)):
            job, = smartrecruiters_source.buscar("acme", "Acme", {})
        self.assertEqual(job.link, detail["postingUrl"])
        self.assertEqual(job.descricao, "Python")

    def test_new_and_legacy_sources_pass_through_same_deduplication(self):
        link = "https://example.test/qa"
        vacancy = Job("QA Engineer", "Exemplo", "Python", link, "Remoto")
        with tempfile.TemporaryDirectory() as folder:
            with (patch.object(job_pipeline, "buscar_vagas", return_value=[vacancy]),
                  patch.object(job_pipeline, "buscar_vagas_himalayas", return_value=[]),
                  patch.object(source_manager, "source_calls", return_value=[("Jobicy", lambda: [vacancy])])):
                result = job_pipeline.executar_pipeline(
                    perfil={"cargo_alvo": "QA Engineer", "tecnologias": ["Python"], "modelo_trabalho": "Remoto"},
                    catalogo={"tecnologias": ["Python"]}, vagas_manuais=[],
                    historico_path=Path(folder) / "historico.json",
                )
        self.assertEqual(len(result["resultados"]), 1)
        self.assertEqual(result["contagens_fontes"]["Jobicy"], 1)
        self.assertEqual(result["contagens_fontes"]["Remotive"], 1)
