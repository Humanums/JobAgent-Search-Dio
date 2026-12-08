import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from app.jobs.job import Job
from app.services import job_pipeline
from app.services.job_filters import corresponde_aos_filtros, facetas_da_vaga
from app.sources import source_manager, source_registry
from app.sources import job_search, remoteok_source, jobicy_source, workingnomads_source, weworkremotely_source


class MultifonteCT036(unittest.TestCase):
    def test_ct036_001_catalogo_mais_ambiente_e_mural_invalido_isolado(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            rows = {key: {"enabled": key != "jobicy"} for key in ("remoteok", "jobicy", "lever")}
            (root / "sources_catalog.json").write_text(json.dumps(rows), encoding="utf-8")
            boards = [{"provider": "lever", "board": "inválido", "company": "A"},
                      {"provider": "lever", "board": "acme", "company": "Acme"}]
            (root / "company_boards.json").write_text(json.dumps(boards), encoding="utf-8")
            with patch.dict("os.environ", {"JAS_SOURCES": "jobicy,desconhecido"}):
                calls = dict(source_registry.source_calls(root))
        self.assertIn("Remote OK", calls)
        self.assertIn("Jobicy", calls)
        self.assertIn("Lever (acme)", calls)
        with self.assertRaises(source_registry.SourceUnavailable):
            calls["Lever (configuração #1)"]()
        with self.assertRaises(source_registry.SourceUnavailable):
            calls["JAS_SOURCES (desconhecido)"]()

    def collect(self, calls):
        metrics = {}
        with patch.object(source_manager, "source_calls", return_value=calls):
            jobs, _, statuses, _ = source_manager.collect_sources(
                [], job_pipeline.validar_vaga, metrics=metrics, require_origin=True
            )
        return jobs, statuses, metrics

    def test_ct036_002_e_010_himalayas_nao_impede_consulta_e_falhas_isoladas(self):
        good = Mock(return_value=[Job("QA", "Acme", "", "https://acme.org/jobs/1", "Remoto")])
        calls = [("Himalayas", Mock(side_effect=RuntimeError("Indisponível"))),
                 ("Jobicy", good), ("Remote OK", Mock(return_value=[]))]
        jobs, statuses, metrics = self.collect(calls)
        good.assert_called_once_with()
        self.assertEqual([name for name, _ in jobs], ["Jobicy"])
        self.assertEqual(statuses, {"Himalayas": "ERRO", "Jobicy": "OK", "Remote OK": "OK"})
        self.assertEqual(metrics["Remote OK"]["recebidas"], 0)

    def test_ct036_003_a_007_adaptadores_identificam_a_propria_origem(self):
        link = "https://carreiras.acme.org/jobs/42?origin=original"
        cases = [
            ("Remotive", "remotive", job_search, "_consultar_api",
             [{"title": "Analista de Qualidade de Software", "company_name": "Acme", "url": link}],
             job_search.buscar_vagas),
            ("Remote OK", "remoteok", remoteok_source, "records",
             [{"position": "QA Engineer", "company": "Acme", "url": link}], lambda: remoteok_source.buscar({})),
            ("Jobicy", "jobicy", jobicy_source, "records",
             [{"jobTitle": "QA Engineer", "companyName": "Acme", "url": link}], lambda: jobicy_source.buscar({})),
            ("Working Nomads", "workingnomads", workingnomads_source, "records",
             [{"title": "QA Engineer", "company_name": "Acme", "url": link}], lambda: workingnomads_source.buscar({})),
            ("We Work Remotely", "weworkremotely", weworkremotely_source, "fetch",
             f"<rss><channel><item><title>Acme: QA Engineer</title><link>{link}</link></item></channel></rss>".encode(),
             lambda: weworkremotely_source.buscar({})),
        ]
        for name, key, module, method, fixture, search in cases:
            with self.subTest(source=name), patch.object(module, method, return_value=fixture):
                jobs, _, _ = self.collect([(name, search)])
                self.assertEqual(len(jobs), 1)
                source, vacancy = jobs[0]
                data = job_pipeline._dados_oportunidade(source, vacancy, None)
                self.assertEqual((data["fonte"], data["source_id"], data["url_original"]), (name, key, link))

    def test_ct036_008_009_011_013_origens_urls_filtros_e_historico(self):
        base = "https://carreiras.acme.org/jobs/42"
        links = [f"{base}?utm_source={source}" for source in ("remotive", "jobicy")]
        jobs = [Job("QA Engineer", "Acme", "Cypress", link, "Remoto", id_fonte=index)
                for index, link in enumerate(links, 1)]
        with tempfile.TemporaryDirectory() as folder:
            history = Path(folder) / "historico.json"
            with (
                patch.object(job_pipeline, "buscar_vagas", return_value=jobs[:1]),
                patch.object(job_pipeline, "buscar_vagas_himalayas", return_value=[]),
                patch.object(source_manager, "source_calls", return_value=[("Jobicy", lambda: jobs[1:])]),
            ):
                result = job_pipeline.executar_pipeline(vagas_manuais=[], historico_path=history)
            state = source_manager.load_runtime(history.with_name("sources_runtime.json"))
        record, = result["resultados"]
        self.assertEqual({entry["source_id"] for entry in record["origens"]}, {"remotive", "jobicy"})
        self.assertEqual({entry["url_original"] for entry in record["origens"]}, set(links))
        self.assertTrue(corresponde_aos_filtros(facetas_da_vaga(record), ({"remoto"}, set(), set(), set())))
        for source in ("Jobicy", "Remotive", "Himalayas"):
            self.assertEqual(len(state[source]["history"]), 1)

    def test_ct036_014_rejeita_origem_ausente(self):
        jobs, _, metrics = self.collect([("", lambda: [Job("QA", "A", "", "", "Remoto")])])
        self.assertEqual(jobs, [])
        self.assertEqual(metrics[""]["descartadas"], 1)
        self.assertIn("Origem sem identificador no registro", metrics[""]["motivos_descarte"])

    def test_ct036_011_escopo_exclui_restricao_geografica_sem_perder_fonte_valida(self):
        url = "https://empresa.org/jobs/7"
        us = Job("QA Engineer", "A", "", url, "Remoto", metadados={"localizacao": "US Only"})
        br = Job("QA Engineer", "A", "", url, "Remoto", metadados={"localizacao": "LATAM"})
        perfil = {"cargo_alvo": ["QA Engineer"], "tecnologias": [], "pais": "Brasil",
                  "modelo_trabalho": "Remoto", "busca_estrita": True}
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(job_pipeline, "buscar_vagas", return_value=[us]),
            patch.object(job_pipeline, "buscar_vagas_himalayas", return_value=[]),
            patch.object(source_manager, "source_calls", return_value=[("Jobicy", lambda: [br])]),
        ):
            result = job_pipeline.executar_pipeline(perfil=perfil, vagas_manuais=[],
                                                   historico_path=Path(folder) / "historico.json")
        vacancy, = result["resultados"]
        self.assertEqual({origin["fonte"] for origin in vacancy["origens"]}, {"Remotive", "Jobicy"})
        self.assertEqual(result["metricas_fontes"]["Remotive"]["fora_do_escopo"],
                         {"Residência elegível não confirmada pela fonte": 1})
        self.assertNotIn("fora_do_escopo", result["metricas_fontes"]["Jobicy"])
