import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import requests

from app.sources import (
    adzuna_source, arbeitnow_source, ashby_source, corporate_sources, greenhouse_source,
    jobicy_source, jooble_source, lever_source, remoteok_source, source_http,
    source_manager, source_registry, workingnomads_source,
)


class ExpandedSourcesTests(unittest.TestCase):
    def test_json_feeds_and_ats_normalize_native_fields(self):
        link = "https://example.test/qa"
        cases = [
            (remoteok_source, ({},), {"position": "QA", "company": "Acme", "url": link, "id": 42}),
            (jobicy_source, ({},), {"jobTitle": "QA", "companyName": "Acme", "url": link, "id": 42}),
            (workingnomads_source, ({},), {"title": "QA", "company_name": "Acme", "url": link, "id": 42}),
            (arbeitnow_source, ({},), {"title": "QA", "company_name": "Acme", "url": link, "slug": "42"}),
            (greenhouse_source, ("acme", "Acme", {}), {"title": "QA", "absolute_url": link, "id": 42}),
            (lever_source, ("acme", "Acme", {}), {"text": "QA", "hostedUrl": link, "id": 42}),
            (ashby_source, ("acme", "Acme", {}), {"title": "QA", "jobUrl": link, "id": 42}),
            (adzuna_source, ({},), {"title": "QA", "company": {"display_name": "Acme"}, "redirect_url": link, "id": 42}),
            (jooble_source, ({},), {"title": "QA", "company": "Acme", "link": link, "id": 42}),
        ]
        credentials = {"ADZUNA_APP_ID": "id-test", "ADZUNA_APP_KEY": "key-test", "JOOBLE_API_KEY": "test"}
        with patch.dict("os.environ", credentials):
            for module, args, row in cases:
                with self.subTest(provider=module.__name__):
                    with patch.object(module, "records", return_value=[row]):
                        job, = module.buscar(*args)
                    self.assertEqual((job.titulo, job.empresa, job.id_fonte, job.link), ("QA", "Acme", "42", link))
                    with patch.object(module, "records", return_value=[]):
                        self.assertEqual(module.buscar(*args), [])

    def test_corporate_json_adapters(self):
        url = "https://example.test/qa"
        fixtures = [
            (corporate_sources.workable, {"title": "QA", "url": url, "shortcode": "42"}),
            (corporate_sources.recruitee, {"title": "QA", "careers_url": url, "id": 42}),
            (corporate_sources.bamboohr, {"jobOpeningName": "QA", "id": 42}),
        ]
        for fetch, row in fixtures:
            with self.subTest(provider=fetch.__name__), patch.object(corporate_sources, "records", return_value=[row]):
                job, = fetch("acme", "Acme", {})
                self.assertEqual((job.titulo, job.empresa, job.id_fonte), ("QA", "Acme", "42"))

    def test_corporate_xml_adapters(self):
        personio = b"<workzag-jobs><position><id>42</id><name>QA</name><office>Berlin</office></position></workzag-jobs>"
        teamtailor = b"<rss><channel><item><title>QA</title><guid>42</guid><link>https://example.test/qa</link></item></channel></rss>"
        for fetch, body in [(corporate_sources.personio, personio), (corporate_sources.teamtailor, teamtailor)]:
            with self.subTest(provider=fetch.__name__), patch.object(corporate_sources, "fetch", return_value=body):
                job, = fetch("acme", "Acme", {})
                self.assertEqual((job.titulo, job.id_fonte), ("QA", "42"))

    def test_workday_requires_permission_and_paginates(self):
        rows = [{"title": "QA", "externalPath": f"/job/BR/QA-{n}"} for n in range(20)]
        with patch.object(corporate_sources, "records", side_effect=[rows, rows[:1]]) as request:
            with self.assertRaises(ValueError):
                corporate_sources.workday("acme", "Acme", {})
            request.assert_not_called()
            jobs = corporate_sources.workday("acme", "Acme", {"authorized": True, "shard": "wd1", "site": "Careers"})
        self.assertEqual(len(jobs), 21)
        self.assertEqual([call.kwargs["json"]["offset"] for call in request.call_args_list], [0, 20])
        self.assertTrue(all(job.link.startswith("https://acme.wd1.myworkdayjobs.com/Careers/job/") for job in jobs))

    def test_arbeitnow_gate_applies_to_environment_override(self):
        with patch.dict("os.environ", {"JAS_SOURCES": "arbeitnow"}):
            fetch = dict(source_registry.source_calls())["Arbeitnow"]
        with self.assertRaisesRegex(ValueError, "autorização"):
            fetch()

    def test_transport_timeout_and_http_429(self):
        with patch.object(source_http.requests, "request", side_effect=requests.Timeout("secret")):
            with self.assertRaisesRegex(RuntimeError, "Tempo limite") as error:
                source_http.fetch("https://example.test")
            self.assertNotIn("secret", str(error.exception))
        from unittest.mock import MagicMock
        response = MagicMock()
        response.__enter__.return_value.status_code = 429
        with patch.object(source_http.requests, "request", return_value=response):
            with self.assertRaisesRegex(RuntimeError, "HTTP 429"):
                source_http.fetch("https://example.test")

    def test_invalid_links_expiration_and_metadata(self):
        self.assertIsNone(source_http.opportunity("QA", "Acme", "", "javascript:alert(1)"))
        self.assertIsNone(source_http.opportunity("QA", "Acme", "", "https://example.test", expires="2000-01-01"))
        job = source_http.opportunity("QA", "Acme", "", "https://example.test",
                                      metadata={"salario": {"min": 0}, "localizacao": "Recife"})
        self.assertEqual(job.metadados, {"salario": {"min": 0}, "localizacao": "Recife"})

    def test_runtime_preserves_sources_across_concurrent_updates(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "state.json"
            reports = [{"last_query": "2026-12-07T00:00:00+00:00", "validas": count} for count in range(6)]
            with ThreadPoolExecutor(max_workers=6) as workers:
                list(workers.map(lambda count: source_manager.record_runtime(path, {str(count): reports[count]}), range(6)))
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {str(i): {**report, "history": [report]} for i, report in enumerate(reports)})
