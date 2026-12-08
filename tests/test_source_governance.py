import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.sources import pinpoint_source, reed_source, source_registry, source_manager
from app.sources.source_panel import source_status


class GovernanceTests(unittest.TestCase):
    def test_complete_catalog_rejects_promoting_unimplemented_source(self):
        catalog = source_registry.read_catalog()
        self.assertGreater(len(catalog), 60)
        self.assertTrue(all(key == row["source_id"] and row["official_url"].startswith("https://")
                            for key, row in catalog.items()))
        self.assertFalse(source_registry.can_enable("linkedin", catalog["linkedin"]))
        self.assertFalse(source_registry.can_enable("arbeitnow", catalog["arbeitnow"]))
        self.assertEqual(catalog["senai"]["covered_by"], "fiesc")

    def test_activation_is_persisted_for_both_clients(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict("os.environ", clear=True):
            root = Path(folder)
            path = root / "sources_catalog.json"
            path.write_text('{"remoteok":{"enabled":false},"linkedin":{"availability":"externo","enabled":false}}',
                            encoding="utf-8")
            with patch.object(source_registry, "DATA", root):
                source_registry.set_enabled("remoteok", True)
                self.assertEqual([name for name, _ in source_registry.source_calls()], ["Remote OK"])
                with self.assertRaises(ValueError):
                    source_registry.set_enabled("linkedin", True)
                source_registry.set_enabled("remoteok", False)
                self.assertEqual(source_registry.source_calls(), [])

    def test_states_distinguish_catalog_connectivity_and_empty_response(self):
        catalog = source_registry.read_catalog()
        with patch.dict("os.environ", clear=True):
            self.assertEqual(source_status("reed", catalog["reed"], True, {}), "AGUARDANDO CREDENCIAIS")
        self.assertEqual(source_status("rippling", catalog["rippling"], False, {}), "CADASTRADA SEM CONECTOR")
        self.assertEqual(source_status("remoteok", catalog["remoteok"], True, {}), "AGUARDANDO CONSULTA")
        self.assertEqual(source_status("remoteok", catalog["remoteok"], True,
                                       {"last_result": "OK", "validas": 0}), "INTEGRADA SEM RESULTADOS")
        self.assertEqual(source_status("remoteok", catalog["remoteok"], True,
                                       {"last_result": "ERRO", "connection_error": False}),
                         "FALHA DE CONFIGURAÇÃO OU RESPOSTA")

    def test_runtime_preserves_older_attempt_and_latest_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "runtime.json"
            older = {"last_query": "2026-12-05T00:00:00+00:00", "validas": 0}
            newer = {"last_query": "2026-12-06T00:00:00+00:00", "validas": 2}
            path.write_text(json.dumps({"FIESC": newer}), encoding="utf-8")
            source_manager.record_runtime(path, {"FIESC": older})
            state = source_manager.load_runtime(path)["FIESC"]
        self.assertEqual(state["validas"], 2)
        self.assertEqual(state["history"], [newer, older])

    def test_pinpoint_ignores_expired_listings_and_hidden_salary(self):
        active = {"id": 1, "title": "QA", "path": "/postings/1", "compensation_minimum": 2000,
                  "compensation_visible": False}
        expired = {**active, "id": 2, "deadline_at": "2001-01-01"}
        with patch.object(pinpoint_source, "records", return_value=[active, expired]) as request:
            job, = pinpoint_source.buscar("acme", "Acme", {})
        self.assertEqual(job.link, "https://acme.pinpointhq.com/postings/1")
        self.assertNotIn("salario", job.metadados)
        self.assertEqual(request.call_args.args[0], "https://acme.pinpointhq.com/postings.json")

    def test_reed_uses_basic_auth_and_bounded_pages(self):
        fixture = {"jobId": 42, "jobUrl": "https://example.test/qa", "jobTitle": "QA", "employerName": "Acme"}
        with patch.dict("os.environ", clear=True), patch.object(reed_source, "records", side_effect=[[fixture]*50, []]) as http:
            with self.assertRaisesRegex(ValueError, "REED_API_KEY"):
                reed_source.buscar({})
            http.assert_not_called()
            with patch.dict("os.environ", {"REED_API_KEY": "chave-ficticia"}):
                jobs = reed_source.buscar({})
        self.assertEqual(len(jobs), 50)
        self.assertEqual(jobs[0].metadados["pais"], "GB")
        self.assertEqual([call.kwargs["params"]["resultsToSkip"] for call in http.call_args_list], [0, 50])
        self.assertEqual(http.call_args.kwargs["auth"], ("chave-ficticia", ""))

    def test_panel_filters_catalog_and_saves_activation(self):
        from streamlit.testing.v1 import AppTest

        with tempfile.TemporaryDirectory() as folder, patch.dict("os.environ", clear=True):
            root = Path(folder)
            catalog = source_registry.read_catalog()
            (root / "sources_catalog.json").write_text(json.dumps(catalog), encoding="utf-8")
            code = ("from pathlib import Path\nfrom app.sources.source_panel import render_sources\n"
                    f"render_sources(Path({str(root / 'state.json')!r}))")
            with patch.object(source_registry, "DATA", root):
                app = AppTest.from_string(code).run()
                next(widget for widget in app.text_input if widget.label == "Pesquisar nome da fonte").set_value("Remote OK").run()
                rows = app.dataframe[0].value
                self.assertEqual(rows["Fonte"].tolist(), ["Remote OK"])
                next(widget for widget in app.checkbox if widget.label == "Ativa nas próximas consultas").set_value(True)
                next(button for button in app.button if button.label == "Salvar ativação da fonte").click().run()
                self.assertFalse(app.exception)
                self.assertTrue(source_registry.read_catalog()["remoteok"]["enabled"])

    def test_duplicate_group_keeps_original_urls_and_native_ids(self):
        from app.services import job_pipeline
        from app.jobs.job import Job

        a = Job("QA Engineer", "Acme", "Python", "https://example.test/qa?id=42", id_fonte=1,
                metadados={"publicada_em": "2026-12-01", "url_candidatura": "https://example.test/apply/42"})
        b = Job("QA Engineer", "Acme", "Python", "https://example.test/qa?id=42&utm_medium=feed", id_fonte=2)
        with tempfile.TemporaryDirectory() as folder:
            with (patch.object(job_pipeline, "buscar_vagas", return_value=[a]),
                  patch.object(job_pipeline, "buscar_vagas_himalayas", return_value=[b]),
                  patch.object(source_manager, "source_calls", return_value=[])):
                result = job_pipeline.executar_pipeline(perfil={"tecnologias": ["Python"]},
                    catalogo={"tecnologias": ["Python"]}, vagas_manuais=[], historico_path=Path(folder) / "history.json")
        item, = result["resultados"]
        self.assertEqual(item["classificacao"], "REUTILIZAR")
        self.assertEqual({(entry["source_id"], entry["id_original"], entry["url_original"])
                          for entry in item["origens"]},
                         {("remotive", 1, a.link), ("himalayas", 2, b.link)})
        self.assertEqual(item["oportunidade"]["id_interno"], item["chave"])
