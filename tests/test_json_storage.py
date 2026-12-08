import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


class JsonStorageTests(unittest.TestCase):
    def setUp(self):
        from app.services import json_storage

        self.storage = json_storage
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "historico.json"

    def test_missing_and_invalid_files(self):
        self.assertEqual(self.storage.ler_lista_json(self.path), [])
        for content in (b"[{", b"{}", b"\xff", b"[NaN]", b"[Infinity]"):
            with self.subTest(content=content):
                self.path.write_bytes(content)
                with self.assertRaises(self.storage.ErroPersistencia):
                    self.storage.ler_lista_json(self.path)
                self.assertEqual(self.path.read_bytes(), content)

    def test_reads_bom_and_replaces_with_complete_utf8_json(self):
        self.path.write_text("[null]", encoding="utf-8-sig")
        self.assertEqual(self.storage.ler_lista_json(self.path), [None])
        with self.storage.bloquear_json(self.path):
            self.storage.gravar_json_atomico(self.path, [{"cargo": "Análise"}])
        self.assertEqual(
            json.loads(self.path.read_text(encoding="utf-8")), [{"cargo": "Análise"}]
        )
        self.assertEqual(list(self.path.parent.glob("*.tmp")), [])

    def test_failed_replace_preserves_original_and_cleans_temporary(self):
        self.path.write_bytes(b"[null]")
        with (
            patch.object(self.storage.os, "replace", side_effect=PermissionError),
            self.assertRaises(self.storage.ErroPersistencia),
        ):
            self.storage.gravar_json_atomico(self.path, [{"cargo": "QA"}])
        self.assertEqual(self.path.read_bytes(), b"[null]")
        self.assertEqual(list(self.path.parent.glob("*.tmp")), [])

    def test_busy_lock_reports_error_and_can_be_acquired_after_release(self):
        with self.storage.bloquear_json(self.path):
            with self.assertRaisesRegex(self.storage.ErroPersistencia, "está em uso"):
                with self.storage.bloquear_json(self.path, timeout=0):
                    self.fail("Um segundo descritor adquiriu o bloqueio.")
        with self.storage.bloquear_json(self.path, timeout=0):
            pass
