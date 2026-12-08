import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from app.jobs.job import Job
from app.services import job_pipeline as pipeline
from app.services.json_storage import ErroPersistencia


WEB_PATH = Path(__file__).resolve().parents[1] / "app" / "web.py"


class WebPersistenceTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(pipeline, "record_runtime"))
        for name, value in {
            "carregar_perfil": {"cargo_alvo": ["QA"], "tecnologias": ["Python"]},
            "carregar_catalogo": {"tecnologias": ["Python"]},
            "buscar_vagas": [Job("QA", "Empresa", "Python", "https://example.test/qa")],
            "buscar_vagas_himalayas": [],
            "carregar_historico": [],
            "carregar_vagas_manuais": [],
        }.items():
            self.enterContext(patch.object(pipeline, name, return_value=value))

    def click(self, app, label):
        return next(button for button in app.button if label in button.label).click().run()

    def test_manual_read_failure_keeps_external_search_available(self):
        pipeline.carregar_vagas_manuais.side_effect = ErroPersistencia("JSON manual inválido.")
        app = self.click(AppTest.from_file(WEB_PATH).run(), "Buscar oportunidades")
        self.assertFalse(app.exception)
        self.assertTrue(any("JSON manual inválido" in item.value for item in app.warning))
        self.assertEqual(app.session_state["resultado_pipeline"]["resumo"]["total_unico"], 1)

    def test_form_sends_only_new_record_and_displays_write_failure(self):
        with patch.object(
            pipeline, "salvar_vagas_manuais", side_effect=ErroPersistencia("Gravação indisponível.")
        ) as save:
            app = AppTest.from_file(WEB_PATH).run()
            next(field for field in app.text_input if field.label == "Cargo").set_value("QA")
            next(field for field in app.text_input if field.label == "Empresa").set_value("Empresa")
            app = self.click(app, "Adicionar vaga")
            self.assertFalse(app.exception)
            self.assertTrue(any("Gravação indisponível" in item.value for item in app.error))
            self.assertFalse(any("Vaga adicionada" in item.value for item in app.success))
            self.assertEqual(len(save.call_args.args[0]), 1)

    def test_seen_write_failure_does_not_change_status_or_counts(self):
        with patch.object(
            pipeline,
            "marcar_vaga_visualizada",
            side_effect=ErroPersistencia("Histórico indisponível para gravação."),
        ):
            app = self.click(AppTest.from_file(WEB_PATH).run(), "Buscar oportunidades")
            app = self.click(app, "Marcar como visualizada")
        self.assertFalse(app.exception)
        self.assertTrue(any("Histórico indisponível" in item.value for item in app.error))
        result = app.session_state["resultado_pipeline"]
        self.assertEqual(result["resultados"][0]["status"], "NOVA")
        self.assertEqual(result["resumo"]["visualizadas"], 0)

    def test_history_read_failure_warns_and_disables_marking(self):
        pipeline.carregar_historico.side_effect = ErroPersistencia("JSON do histórico inválido.")
        app = self.click(AppTest.from_file(WEB_PATH).run(), "Buscar oportunidades")
        self.assertFalse(app.exception)
        self.assertTrue(any("JSON do histórico inválido" in item.value for item in app.warning))
        self.assertNotIn("Marcar como visualizada", [button.label for button in app.button])
