import json
import io
import runpy
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from app.jobs.job import Job
from app.services import job_pipeline as pipeline
from app.services.json_storage import ErroPersistencia, bloquear_json


def vaga(numero):
    return {
        "titulo": f"Analista QA {numero}",
        "empresa": "Empresa de teste",
        "descricao": "Descrição",
        "link": f"https://example.test/vagas/{numero}",
        "modelo_trabalho": "híbrido",
    }


def resultado(numero):
    return {"vaga": Job(**vaga(numero)), "fonte": "Manual"}


class JobPersistenceTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.manual = Path(directory.name) / "vagas.json"
        self.history = Path(directory.name) / "historico.json"

    def search(self, *, hide_seen=False):
        with (
            patch.object(pipeline, "buscar_vagas", return_value=[]),
            patch.object(pipeline, "buscar_vagas_himalayas", return_value=[]),
        ):
            return pipeline.executar_pipeline(
                perfil={}, catalogo={}, vagas_manuais=[vaga(1)],
                historico_path=self.history, ocultar_visualizadas=hide_seen,
            )

    def test_null_manual_entries_are_skipped_and_original_records_are_preserved(self):
        original = {**vaga(1), "campo_legado": "valor preservado"}
        data = [None, original, vaga(1)]
        self.manual.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(pipeline.carregar_vagas_manuais(self.manual), data[1:])
        self.assertEqual(
            pipeline.salvar_vagas_manuais([vaga(1), vaga(2)], self.manual),
            [original, vaga(1), vaga(2)],
        )
        self.assertEqual(json.loads(self.manual.read_text(encoding="utf-8")), data + [vaga(2)])

    def test_corrupt_manual_file_is_never_overwritten(self):
        for content in (b"[{", b"{}", b"[false]", b"\xff"):
            with self.subTest(content=content):
                self.manual.write_bytes(content)
                with self.assertRaises(ErroPersistencia):
                    pipeline.carregar_vagas_manuais(self.manual)
                with self.assertRaises(ErroPersistencia):
                    pipeline.salvar_vagas_manuais([vaga(1)], self.manual)
                self.assertEqual(self.manual.read_bytes(), content)

    def test_null_history_entries_are_skipped_and_legacy_records_are_kept(self):
        legacy = {"cargo": vaga(1)["titulo"], "empresa": vaga(1)["empresa"],
                  "link": vaga(1)["link"], "campo_legado": "preservado"}
        self.history.write_text(json.dumps([None, legacy]), encoding="utf-8")
        self.assertEqual(self.search()["resumo"]["visualizadas"], 1)
        self.assertEqual(self.search(hide_seen=True)["resultados"], [])
        self.assertEqual(pipeline.carregar_historico(self.history), [legacy])
        pipeline.marcar_vaga_visualizada(resultado(1), self.history)
        pipeline.registrar_visualizadas_cli([vaga(1), {**vaga(2), "cargo": "QA"}], self.history)
        stored = json.loads(self.history.read_text(encoding="utf-8"))
        self.assertIsNone(stored[0])
        self.assertEqual(stored[1]["campo_legado"], "preservado")
        self.assertEqual([record["link"] for record in stored[1:]], [vaga(1)["link"], vaga(2)["link"]])

    def test_corrupt_history_allows_search_with_unknown_status_and_rejects_writes(self):
        for content in (b"[{", b"null", b"[123]", b'[{"chave":[]}]'):
            with self.subTest(content=content):
                self.history.write_bytes(content)
                search = self.search(hide_seen=True)
                self.assertTrue(search["erro_historico"])
                self.assertEqual(search["resultados"][0]["status"], "HISTÓRICO INDISPONÍVEL")
                self.assertEqual(search["resumo"]["novas"], 0)
                with self.assertRaises(ErroPersistencia):
                    pipeline.marcar_vaga_visualizada(resultado(1), self.history)
                with self.assertRaises(ErroPersistencia):
                    pipeline.registrar_visualizadas_cli([], self.history)
                self.assertEqual(self.history.read_bytes(), content)

    def test_concurrent_manual_and_web_cli_history_updates_preserve_all_records(self):
        def register(number):
            item = vaga(number)
            pipeline.salvar_vagas_manuais([item], self.manual)
            if number % 2:
                pipeline.marcar_vaga_visualizada(resultado(number), self.history)
            else:
                pipeline.registrar_visualizadas_cli([{**item, "cargo": item["titulo"]}], self.history)

        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(register, range(16)))

        links = {vaga(number)["link"] for number in range(16)}
        for records in (
            pipeline.carregar_vagas_manuais(self.manual),
            pipeline.carregar_historico(self.history),
        ):
            self.assertEqual(len(records), len(links))
            self.assertEqual({item["link"] for item in records}, links)

    def test_lock_is_shared_across_independent_processes(self):
        script = """
import sys
from app.services.json_storage import ErroPersistencia, bloquear_json
try:
    with bloquear_json(sys.argv[1], timeout=0):
        pass
except ErroPersistencia as erro:
    if "em uso" not in str(erro):
        raise
    sys.exit(7)
"""
        command = [sys.executable, "-B", "-c", script, str(self.history)]
        with bloquear_json(self.history):
            self.assertEqual(subprocess.run(command, timeout=10).returncode, 7)
        self.assertEqual(subprocess.run(command, timeout=10).returncode, 0)

    def test_cli_entry_point_preserves_history_written_during_search(self):
        root = self.history.parent
        data = root / "data"
        app = root / "app"
        data.mkdir()
        app.mkdir()
        cli = app / "main.py"
        cli.write_bytes((Path(__file__).resolve().parents[1] / "app" / "main.py").read_bytes())
        history = data / "historico_vagas.json"
        history.write_text("[null]", encoding="utf-8")
        (data / "profile.json").write_text(json.dumps({
            "cargo_alvo": ["Analista QA"], "modelo_trabalho": "híbrido",
            "tecnologias": ["Python"], "experiencia_qa_anos": 1,
        }), encoding="utf-8-sig")
        (data / "technologies.json").write_text(
            '{"tecnologias": ["Python"]}', encoding="utf-8"
        )

        def source():
            pipeline.marcar_vaga_visualizada(resultado(2), history)
            return [Job(**{**vaga(1), "descricao": "Python"})]

        with (
            patch.object(pipeline, "buscar_vagas", side_effect=source),
            patch.object(pipeline, "buscar_vagas_himalayas", return_value=[]),
            patch("builtins.input", side_effect=["n", "s"]),
            redirect_stdout(io.StringIO()),
        ):
            runpy.run_path(str(cli), run_name="__main__")

        stored = json.loads(history.read_text(encoding="utf-8"))
        self.assertIsNone(stored[0])
        self.assertEqual([item["link"] for item in stored[1:]], [vaga(2)["link"], vaga(1)["link"]])
        exported = json.loads((data / "resultados.json").read_text(encoding="utf-8"))
        self.assertEqual([item["link"] for item in exported], [vaga(1)["link"]])
