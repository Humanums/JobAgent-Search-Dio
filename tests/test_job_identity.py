import io
import json
import runpy
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

from streamlit.testing.v1 import AppTest

from app.jobs.identity import agrupar_vagas, criar_chave_vaga, url_canonica
from app.jobs.job import Job
from app.services import job_pipeline as pipeline
from app.sources import himalayas_source, job_search


APP = Path(__file__).resolve().parents[1] / "app"


def vaga(link="", *, empresa="Distribuidora", descricao="Python", **identidade):
    return Job("Analista QA", empresa, descricao, link, "remoto", **identidade)


class JobIdentityTests(unittest.TestCase):
    def test_tracking_fragment_and_trailing_slash(self):
        link = "https://EXAMPLE.test:443/jobs/?id=7&UTM_campaign=x&gclid=y&source=z#details"
        self.assertEqual(url_canonica(link), "https://example.test/jobs?id=7&source=z")
        self.assertEqual(
            criar_chave_vaga("QA", "Empresa", link),
            criar_chave_vaga("QA", "Empresa", "https://example.test/jobs?source=z&id=7"),
        )

    def test_query_ids_routes_and_repeated_values_are_distinct(self):
        for base, first, second in [
            ("https://example.test/jobs?", "id=7", "id=8"),
            ("https://example.test/#", "/jobs/7", "/jobs/8"),
            ("https://example.test/#", "job-7", "job-8"),
            ("https://example.test/jobs?", "id=7&id=8", "id=8&id=7"),
        ]:
            with self.subTest(base=base, first=first):
                self.assertNotEqual(
                    criar_chave_vaga("QA", "Empresa", base + first),
                    criar_chave_vaga("QA", "Empresa", base + second),
                )

    def test_malformed_urls_fall_back_to_metadata(self):
        for link in ("https://[broken", "https://host:bad/jobs", "https://host/jobs?x=%FF"):
            with self.subTest(link=link):
                self.assertIsNone(url_canonica(link))
                self.assertEqual(criar_chave_vaga("QA", "Empresa", link), criar_chave_vaga("QA", "Empresa"))

    def test_linkless_records_use_company_title_and_description(self):
        grupos = agrupar_vagas([
            ("Manual", vaga()),
            ("Himalayas", vaga()),
            ("Manual", vaga(descricao="Java")),
            ("Manual", vaga(empresa="Outra empresa")),
        ])
        self.assertEqual(len(grupos), 3)

    def test_alternate_application_link_links_sources_without_collapsing_other_postings(self):
        aplicacao = "https://ats.example.test/jobs?id=7"
        grupos = agrupar_vagas([
            ("Remotive", vaga(aplicacao, id_fonte=100)),
            ("Himalayas", vaga("https://listing.test/role", id_fonte=200,
                               links_alternativos=(aplicacao + "&fbclid=x",))),
            ("Manual", vaga("https://ats.example.test/jobs?id=8")),
            ("Manual", vaga(aplicacao, empresa="Outra empresa")),
        ])
        self.assertEqual(len(grupos), 3)
        self.assertEqual(len(grupos[0][2]), 4)

    def test_source_ids_are_scoped_and_same_source_conflicts_stay_separate(self):
        link = "https://ats.example.test/jobs/qa"
        grupos = agrupar_vagas([
            ("Remotive", vaga(link, id_fonte=12)),
            ("Remotive", vaga(link, id_fonte=13)),
            ("Remotive", vaga("", id_fonte=12)),
            ("Himalayas", vaga("", id_fonte=12)),
        ])
        self.assertEqual(len(grupos), 3)
        self.assertEqual(len({grupo[3] for grupo in grupos}), 3)

    def test_generic_career_link_does_not_override_two_posting_urls(self):
        generico = "https://empresa.test/careers"
        grupos = agrupar_vagas([
            ("Remotive", vaga(generico, links_alternativos=("https://ats.test/jobs/1",))),
            ("Himalayas", vaga(generico, links_alternativos=("https://ats.test/jobs/2",))),
        ])
        self.assertEqual(len(grupos), 2)

    def test_ambiguous_shared_url_does_not_pick_first_provider_record(self):
        link = "https://ats.example.test/jobs/qa"
        grupos = agrupar_vagas([
            ("Remotive", vaga(link, id_fonte=1)),
            ("Himalayas", vaga(link, id_fonte=2)),
            ("Himalayas", vaga(link, id_fonte=3)),
        ])
        self.assertEqual(len(grupos), 3)

    def test_adapters_retain_native_identifiers_and_alternate_urls(self):
        def payload(**fields):
            response = Mock()
            response.json.return_value = {"jobs": [{"title": "QA Engineer", **fields}]}
            return response

        with patch.object(job_search.requests, "get", return_value=payload(id=8)):
            remotive, = job_search.buscar_vagas()
        with patch.object(himalayas_source.requests, "get", return_value=payload(
            guid="h8", applicationLink="https://ats.test/jobs/8", url="https://listing.test/job"
        )):
            himalayas, = himalayas_source.buscar_vagas_himalayas()
        self.assertEqual((remotive.id_fonte, remotive.link), (8, ""))
        self.assertEqual(himalayas.id_fonte, "h8")
        self.assertIn("https://listing.test/job", himalayas.links_alternativos)


class IdentityHistoryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.data = self.root / "data"
        self.data.mkdir()
        self.history = self.data / "historico_vagas.json"
        self.manual = self.data / "vagas_manuais.json"
        self.profile = {"cargo_alvo": ["Analista QA"], "tecnologias": ["Python"], "modelo_trabalho": "remoto"}
        self.catalog = {"tecnologias": ["Python"]}
        self.first = "https://ats.test/jobs?id=1"
        self.second = "https://ats.test/jobs?id=2"

    def search(self, first, second=()):
        with (
            patch.object(pipeline, "buscar_vagas", return_value=list(first)),
            patch.object(pipeline, "buscar_vagas_himalayas", return_value=list(second)),
        ):
            return pipeline.executar_pipeline(
                perfil=self.profile, catalogo=self.catalog, historico_path=self.history
            )["resultados"]

    def write_history(self, data):
        self.history.write_text(json.dumps(data), encoding="utf-8")

    def test_legacy_migration_uses_original_query_and_preserves_all_records(self):
        old_key = "url:https://ats.test/jobs"
        old = {"chave": old_key, "cargo": "Analista QA", "empresa": "Distribuidora",
               "link": self.first + "&utm_source=email", "campo_legado": 42}
        uncertain = {**old, "link": ""}
        self.write_history([None, old, uncertain])
        before = self.history.read_bytes()
        visivel, nova = self.search([vaga(self.first), vaga(self.second)])
        self.assertEqual((visivel["status"], nova["status"]), ("JÁ VISUALIZADA", "NOVA"))
        self.assertEqual(self.history.read_bytes(), before)
        pipeline.marcar_vaga_visualizada(nova, self.history)
        stored = json.loads(self.history.read_text(encoding="utf-8"))
        self.assertEqual(len(stored), 4)
        self.assertIsNone(stored[0])
        self.assertEqual(stored[1]["chave_legada"], old_key)
        self.assertEqual(stored[1]["campo_legado"], 42)
        self.assertEqual(stored[2], uncertain)
        self.assertTrue(all(item["status"] == "JÁ VISUALIZADA" for item in self.search([
            vaga(self.first), vaga(self.second)
        ])))

    def test_source_switch_preserves_seen_status_through_stored_aliases(self):
        remotive = vaga(self.first, id_fonte=11)
        himalayas = vaga("https://listing.test/qa", id_fonte=22, links_alternativos=(self.first,))
        merged, = self.search([remotive], [himalayas])
        pipeline.marcar_vaga_visualizada(merged, self.history)
        from_himalayas, = self.search([], [vaga("https://listing.test/qa", id_fonte=22)])
        self.assertEqual(from_himalayas["status"], "JÁ VISUALIZADA")

    def test_ambiguous_legacy_url_does_not_mark_distinct_native_ids(self):
        self.write_history([{"cargo": "Analista QA", "empresa": "Distribuidora", "link": self.first}])
        jobs = [vaga(self.first, id_fonte=11), vaga(self.first, id_fonte=12)]
        found = self.search(jobs)
        self.assertEqual([item["status"] for item in found], ["NOVA", "NOVA"])
        pipeline.marcar_vaga_visualizada(found[0], self.history)
        self.assertEqual([item["status"] for item in self.search(jobs)], ["JÁ VISUALIZADA", "NOVA"])

    def test_save_manual_distinct_query_ids_and_malformed_link_do_not_break_search(self):
        jobs = [vaga(self.first), vaga(self.first + "&utm_source=x"), vaga(self.second),
                vaga("https://[broken", descricao="Java")]
        self.assertEqual(len(pipeline.salvar_vagas_manuais(jobs, self.manual)), 3)
        self.assertEqual(len(self.search(jobs)), 3)

    def test_cli_and_streamlit_share_identity_results_and_explicit_history(self):
        cli = self.root / "app" / "main.py"
        cli.parent.mkdir()
        cli.write_bytes((APP / "main.py").read_bytes())
        self.write_history([{"cargo": "Analista QA", "empresa": "Distribuidora", "link": self.first}])
        initial_history = self.history.read_bytes()
        pipeline.salvar_vagas_manuais([vaga(self.second)], self.manual)
        read_history = pipeline.carregar_historico
        read_manual = pipeline.carregar_vagas_manuais

        def web_search(app):
            return next(b for b in app.button if "Buscar oportunidades" in b.label).click().run()

        def run_cli(mark):
            with patch("builtins.input", side_effect=["n", mark]), redirect_stdout(io.StringIO()):
                runpy.run_path(str(cli), run_name="__main__")
            return json.loads((self.data / "resultados.json").read_text(encoding="utf-8"))

        with (
            patch.object(pipeline, "carregar_perfil", return_value=self.profile),
            patch.object(pipeline, "carregar_catalogo", return_value=self.catalog),
            patch.object(pipeline, "record_runtime"),
            patch.object(pipeline, "carregar_historico", side_effect=lambda _: read_history(self.history)),
            patch.object(pipeline, "carregar_vagas_manuais", side_effect=lambda *_: read_manual(self.manual)),
            patch.object(pipeline, "buscar_vagas", return_value=[vaga(self.first, id_fonte=11)]),
            patch.object(pipeline, "buscar_vagas_himalayas", return_value=[vaga(self.first + "&gclid=x", id_fonte=22)]),
        ):
            web = web_search(AppTest.from_file(APP / "web.py").run())
            self.assertFalse(web.exception)
            cli_results = run_cli("n")
            web_results = web.session_state["resultado_pipeline"]["resultados"]
            self.assertEqual(len(cli_results), 2)
            self.assertEqual(
                [(item["chave"], item["status"]) for item in web_results],
                [(item["chave"], item["status"]) for item in cli_results],
            )
            self.assertEqual(self.history.read_bytes(), initial_history)
            run_cli("s")
            web = web_search(web)
            self.assertFalse(web.exception)
            self.assertEqual(web.session_state["resultado_pipeline"]["resumo"]["visualizadas"], 2)
