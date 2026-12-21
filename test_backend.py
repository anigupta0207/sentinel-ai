import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend import storage
from backend.main import app
from sender import enqueue, deliver


class BackendTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        override = patch.object(storage, "DATA", Path(folder.name))
        override.start()
        self.addCleanup(override.stop)
        client = TestClient(app)
        self.client = client.__enter__()
        self.addCleanup(client.__exit__, None, None, None)
        self.headers = {"X-Agent-Key": app.state.key}
        self.row = dict(sample_id="423aff61-19e3-4329-a45d-4784fdd74320", run_id="lab",
                        timestamp="2026-12-21T04:00:00Z", cpu_pct=20, mem_pct=60,
                        disk_pct=50, status="UP", http_code=200, latency_ms=12)

    def post(self, **changes):
        return self.client.post("/metrics", json=self.row | changes, headers=self.headers)

    def test_auth(self):
        self.assertEqual(self.client.post("/metrics", json=self.row).status_code, 401)

    def test_validation(self):
        for change in [dict(cpu_pct=101), dict(status="DOWN"), dict(latency_ms=-1)]:
            self.assertEqual(self.post(**change).status_code, 422)

    def test_retry(self):
        self.assertEqual(self.post().json()["result"], "stored")
        self.assertEqual(self.post().json()["result"], "duplicate")
        self.assertEqual(self.post(mem_pct=8).status_code, 409)
        self.assertEqual(self.client.get("/summary").json()["total"], 1)

    def test_outbox(self):
        enqueue(self.row)
        self.assertTrue(deliver(self.client))
        self.assertFalse(deliver(self.client))
        self.assertEqual(self.client.get("/metrics?status=UP").json()[0]["run_id"], "lab")

    def test_down(self):
        self.assertEqual(self.post(status="DOWN", http_code=None, latency_ms=None).status_code, 200)
        self.assertEqual(self.client.get("/metrics?status=UP").json(), [])
        self.assertEqual(self.client.get("/metrics?run_id=other").json(), [])
