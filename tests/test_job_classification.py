import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from app.jobs.job import Job
from app.services import job_pipeline as pipeline
from app.services.job_classification import (
    PREFIXO_REVISAO,
    classificar_oportunidades,
    classificar_vaga,
)

WEB = Path(__file__).resolve().parents[1] / "app/web.py"


def vaga(link="https://example.test/jobs?id=1", *, titulo="QA Engineer",
         empresa="Empresa Fictícia", descricao="Automação com Python", **dados):
    return Job(titulo, empresa, descricao, link, "remoto", **dados)


class ClassificationTests(unittest.TestCase):
    def comparar(self, recebida, existente, fonte="Remotive", outra_fonte="Remotive"):
        return classificar_vaga(recebida, fonte, [(outra_fonte, existente)])

    def test_ct001_canonical_url_reuses_original_object(self):
        original = vaga("https://example.test/vaga")
        grupo, decisao = self.comparar(vaga("https://EXAMPLE.test/vaga/"), original)
        self.assertEqual(decisao["classificacao"], "REUTILIZAR")
        self.assertIs(grupo.vaga, original)
        self.assertEqual(decisao["vaga_referencia"], grupo.principal)

    def test_ct002_tracking_is_ignored_without_dropping_the_job_id(self):
        _, decisao = self.comparar(vaga("https://example.test/jobs?gclid=x&id=1"), vaga())
        self.assertEqual(decisao["classificacao"], "REUTILIZAR")
        self.assertTrue(any("URL canônica" in evidencia for evidencia in decisao["evidencias"]))

    def test_ct003_distinct_query_ids_remain_independent(self):
        grupos = classificar_oportunidades([
            ("Remotive", vaga()), ("Remotive", vaga("https://example.test/jobs?id=2")),
        ])
        self.assertEqual(len(grupos), 2)
        self.assertEqual(len({grupo.principal for grupo, _ in grupos}), 2)
        self.assertTrue(all(item["classificacao"] == "REVISAR" for _, item in grupos))

    def test_ct004_same_title_and_employer_with_distinct_links_requires_review(self):
        _, decisao = self.comparar(vaga("https://other.test/qa"), vaga())
        self.assertEqual(decisao["classificacao"], "REVISAR")
        self.assertTrue(decisao["requer_aprovacao"])
        self.assertEqual(decisao["referencias"][0]["link"], vaga().link)

    def test_ct005_same_title_different_employer_is_a_new_opportunity(self):
        _, decisao = self.comparar(vaga("https://other.test/qa", empresa="Empresa Outra"), vaga())
        self.assertEqual(decisao["classificacao"], "CRIAR")
        self.assertFalse(decisao["referencias"])

    def test_ct006_native_id_reuses_existing_record_unless_material_data_conflicts(self):
        original = vaga(id_fonte=11)
        grupo, decisao = self.comparar(vaga("https://other.test/qa", id_fonte=11), original)
        self.assertEqual(decisao["classificacao"], "REUTILIZAR")
        self.assertIs(grupo.vaga, original)
        self.assertEqual(grupo.vaga.id_fonte, 11)
        grupo, decisao = self.comparar(vaga(empresa="Empresa Outra", id_fonte=11), original)
        self.assertEqual(decisao["classificacao"], "REVISAR")
        self.assertTrue(grupo.principal.startswith(PREFIXO_REVISAO))
        _, decisao = self.comparar(vaga("https://board.test/jobs?id=2", id_fonte=11),
                                    vaga("https://board.test/jobs?id=1", id_fonte=11))
        self.assertEqual(decisao["classificacao"], "REVISAR")
        self.assertIn("Identificadores da URL são diferentes.", decisao["evidencias"])

    def test_ct007_same_id_in_different_sources_is_not_enough(self):
        _, decisao = self.comparar(vaga("https://other.test/qa", id_fonte=5), vaga(id_fonte=5),
                                    fonte="Himalayas", outra_fonte="Remotive")
        self.assertEqual(decisao["classificacao"], "REVISAR")
        self.assertNotIn("Mesmo identificador na mesma fonte.", decisao["evidencias"])

    def test_ct008_shared_url_between_sources_preserves_both_origins(self):
        _, decisao = self.comparar(vaga(id_fonte=42), vaga(id_fonte=1),
                                    fonte="Himalayas", outra_fonte="Remotive")
        self.assertEqual(decisao["classificacao"], "REUTILIZAR")
        self.assertEqual([(d["fonte"], d["id_fonte"]) for d in decisao["origens"]],
                         [("Remotive", 1), ("Himalayas", 42)])

    def test_ct009_complete_linkless_metadata_reuses_record(self):
        _, decisao = self.comparar(vaga("", descricao="automaÇÃO COM Python"), vaga(""))
        self.assertEqual(decisao["classificacao"], "REUTILIZAR")

    def test_ct010_incomplete_metadata_does_not_merge_based_on_title_and_company(self):
        grupos = classificar_oportunidades([
            ("Remotive", vaga("", descricao="")), ("Remotive", vaga("", descricao="")),
        ])
        self.assertEqual(len(grupos), 2)
        self.assertEqual(len({grupo.principal for grupo, _ in grupos}), 2)
        self.assertTrue(all(not grupo.marcacao_segura for grupo, _ in grupos))
        self.assertTrue(all(decisao["classificacao"] == "REVISAR" for _, decisao in grupos))

    def test_ct011_malformed_url_does_not_abort_the_batch(self):
        grupos = classificar_oportunidades([
            ("Remotive", vaga("https://[invalida", descricao="Python")),
            ("Himalayas", vaga(empresa="Outra")),
        ])
        self.assertEqual([decisao["classificacao"] for _, decisao in grupos], ["CRIAR", "CRIAR"])

    def test_ct012_alternate_url_supplies_shared_identity(self):
        grupo, decisao = self.comparar(
            vaga("https://other.test/qa", links_alternativos=(vaga().link + "&utm_source=teste",)),
            vaga(), fonte="Himalayas",
        )
        self.assertEqual(decisao["classificacao"], "REUTILIZAR")
        self.assertEqual(len(grupo.ocorrencias), 2)
        self.assertTrue(decisao["origens"][1]["links_alternativos"])

    def test_shared_url_with_conflicting_employer_or_description_needs_review(self):
        for nova in (vaga(empresa="Empresa Outra"), vaga(descricao="Validação com Java")):
            with self.subTest(empresa=nova.empresa, descricao=nova.descricao):
                grupos = classificar_oportunidades([("Remotive", vaga()), ("Himalayas", nova)])
                self.assertEqual(len(grupos), 2)
                self.assertTrue(all(decisao["classificacao"] == "REVISAR" for _, decisao in grupos))

    def test_small_title_variation_without_shared_identity_requires_review(self):
        _, decisao = self.comparar(vaga("https://other.test/qa", titulo="QA Enginer"), vaga())
        self.assertEqual(decisao["classificacao"], "REVISAR")

    def test_ct014_classifier_is_idempotent_and_does_not_mutate_inputs(self):
        original = vaga(id_fonte=1)
        copia = vaga(id_fonte=2)
        dados = [("Remotive", original), ("Himalayas", copia)]
        anterior = [vars(job).copy() for _, job in dados]
        def resultado():
            return [(g.principal, d) for g, d in classificar_oportunidades(dados)]
        self.assertEqual(resultado(), resultado())
        self.assertEqual(len(resultado()), 1)
        self.assertEqual([vars(job) for _, job in dados], anterior)


class ClassificationIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.history = self.temp / "historico.json"
        self.manual = self.temp / "vagas_manuais.json"

    def executar(self, remotive, himalayas=()):
        with (
            patch.object(pipeline, "buscar_vagas", return_value=list(remotive)),
            patch.object(pipeline, "buscar_vagas_himalayas", return_value=list(himalayas)),
        ):
            return pipeline.executar_pipeline(
                perfil={"tecnologias": ["Python"]}, catalogo={"tecnologias": ["Python"]},
                historico_path=self.history,
            )["resultados"]

    def test_ct013_shared_identity_preserves_legacy_viewed_state_without_rewriting(self):
        original = vaga(id_fonte=1)
        self.history.write_text(json.dumps([
            {"cargo": original.titulo, "empresa": original.empresa,
             "link": original.link, "nota_legada": "preservar"},
        ]), encoding="utf-8")
        antes = self.history.read_bytes()
        item, = self.executar([original], [vaga(id_fonte=42)])
        self.assertEqual((item["classificacao"], item["status"]), ("REUTILIZAR", "JÁ VISUALIZADA"))
        self.assertEqual(self.history.read_bytes(), antes)
        item, = self.executar([original])
        self.assertEqual(item["classificacao"], "REUTILIZAR")
        self.assertTrue(item["vaga_referencia"])

    def test_conflicting_native_id_does_not_leak_a_view_between_versions(self):
        original = vaga(id_fonte=1)
        diferente = vaga(descricao="Validação com Java", id_fonte=1)
        resultados = self.executar([original, diferente])
        self.assertEqual(len(resultados), 2)
        origem = next(item for item in resultados if item["vaga"] is original)
        self.assertTrue(origem["chave"].startswith(PREFIXO_REVISAO))
        pipeline.marcar_vaga_visualizada(origem, self.history)
        registro, = pipeline.carregar_historico(self.history)
        self.assertEqual(registro["chave"], origem["chave"])
        self.assertEqual(self.executar([diferente])[0]["status"], "NOVA")
        self.assertEqual(self.executar([original])[0]["status"], "JÁ VISUALIZADA")

    def test_separate_searches_keep_conflicting_viewed_records(self):
        original = vaga(id_fonte=1)
        diferente = vaga(descricao="Validação com Java", id_fonte=1)
        item, = self.executar([original])
        pipeline.marcar_vaga_visualizada(item, self.history)
        item, = self.executar([diferente])
        self.assertEqual((item["classificacao"], item["status"]), ("REVISAR", "NOVA"))
        pipeline.marcar_vaga_visualizada(item, self.history)
        registros = pipeline.carregar_historico(self.history)
        self.assertEqual([r["descricao"] for r in registros], [original.descricao, diferente.descricao])
        self.assertEqual(self.executar([original])[0]["status"], "JÁ VISUALIZADA")
        self.assertEqual(self.executar([diferente])[0]["status"], "JÁ VISUALIZADA")

    def test_manual_storage_preserves_review_candidates_and_suppresses_strong_duplicates(self):
        a, b = vaga(), vaga(descricao="Validação com Java")
        pipeline.salvar_vagas_manuais([a], self.manual)
        pipeline.salvar_vagas_manuais([b], self.manual)
        antes = self.manual.read_bytes()
        pipeline.salvar_vagas_manuais([b], self.manual)
        self.assertEqual(self.manual.read_bytes(), antes)
        self.assertEqual([r["descricao"] for r in pipeline.carregar_vagas_manuais(self.manual)],
                         [a.descricao, b.descricao])

    def test_ui_displays_all_decisions_and_review_keeps_both_records_and_history(self):
        duplicate_a = vaga("https://example.test/reused?id=1", empresa="Empresa Duplicada", id_fonte=1)
        duplicate_b = vaga("https://example.test/reused?id=1&utm_source=teste", empresa="Empresa Duplicada", id_fonte=2)
        review_a = vaga("https://example.test/review?id=1", empresa="Empresa Revisão")
        review_b = vaga("https://example.test/review?id=2", empresa="Empresa Revisão")
        new = vaga("https://example.test/new?id=1", empresa="Empresa Nova")
        executar = pipeline.executar_pipeline
        self.history.write_text("[]", encoding="utf-8")
        antes = self.history.read_bytes()
        with (
            patch.object(pipeline, "DATA_DIR", self.temp),
            patch.object(pipeline, "carregar_perfil", return_value={"tecnologias": ["Python"]}),
            patch.object(pipeline, "carregar_catalogo", return_value={"tecnologias": ["Python"]}),
            patch.object(pipeline, "buscar_vagas", return_value=[duplicate_a, review_a, new]),
            patch.object(pipeline, "buscar_vagas_himalayas", return_value=[duplicate_b, review_b]),
            patch.object(pipeline, "executar_pipeline",
                         side_effect=lambda **kwargs: executar(historico_path=self.history, **kwargs)),
        ):
            app = AppTest.from_file(WEB, default_timeout=15).run()
            next(b for b in app.button if "Buscar oportunidades" in b.label).click().run()
            self.assertFalse(app.exception)
            self.assertTrue(any(item.value.startswith("REUTILIZAR") for item in app.caption))
            self.assertTrue(any(item.value.startswith("CRIAR") for item in app.caption))
            self.assertEqual(sum(item.value.startswith("REVISAR") for item in app.warning), 2)
            self.assertTrue(any("Vaga relacionada" in item.value for item in app.text))
            next(b for b in app.button if b.label == "Manter separadas").click().run()
            self.assertFalse(app.exception)
            self.assertTrue(any("manter as vagas separadas" in item.value for item in app.info))
            self.assertEqual(int(next(m.value for m in app.metric if m.label == "Vagas encontradas")), 4)
        self.assertEqual(self.history.read_bytes(), antes)
