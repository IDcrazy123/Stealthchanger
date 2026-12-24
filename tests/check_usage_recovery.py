"""KI-015 process crash lab. No printer, credentials or external service required."""
import asyncio
import http.client
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import AsyncMock, Mock, patch

import check_print_scenarios as sim

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "config/scripts/moonraker"))
from afc_usage import UsageJournal  # noqa: E402

CRASH = 71
SOURCES = Path(sys.argv.pop(1)).resolve()


class Spoolman(BaseHTTPRequestHandler):
    def do_PUT(self):
        length = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["use_length"]
        self.server.ledger.append((self.path, length))
        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *args):
        pass


class Client:
    def __init__(self, port, stage):
        self.port, self.stage = port, stage

    async def request(self, method, url, body):
        if self.stage == "before-put":
            os._exit(CRASH)
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=3)
        try:
            conn.request(method, "/api/" + url.split("/api/")[1], json.dumps(body),
                         {"Content-Type": "application/json"})
            response = conn.getresponse()
            response.read()
            if self.stage == "after-put":
                os._exit(CRASH)
            return Mock(status_code=response.status, has_error=lambda: response.status >= 400)
        finally:
            conn.close()


def setup(path, port, stage):
    r = sim.rig(sim.patched, guard=True)
    m = r.moon
    m.spoolman_url = f"http://127.0.0.1:{port}/api"
    m.http_client = Client(port, stage)
    m.eventloop = Mock()
    m.eventloop.get_loop_time.return_value = 10
    m.sync_rate_seconds, m.is_closing, m.ws_connected = 5, False, False
    m.database.get_item = AsyncMock(return_value=None)
    m.spool_check_task = m.spoolman_ws = None
    m.report_timer = Mock()
    m._connect_websocket = Mock(return_value=None)
    m.eventloop.create_task.return_value = None
    m._usage = UsageJournal(m, path)
    return r


async def worker(r, stage):
    m = r.moon
    await m.component_init()
    if stage != "recover":
        r.select(0)
        r.move(7)
        r.move(0, 1)
        r.move(1, 1)  # delayed activation, held for review
        r.select(1)
        r.move(4, 1)
        await m._usage.tick(0)
        if stage == "offline":
            os._exit(CRASH)
        if stage == "shutdown":
            r.move(6, 1)
            await m.close()
            return
    m.ws_connected = True
    await m.report_extrusion(5)
    if stage == "committed":
        os._exit(CRASH)
    print(json.dumps(await m._handle_status_request(None)))
    await m.close()


class Recovery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = str(Path(tmp.name) / "usage.sqlite")
        self.server = HTTPServer(("127.0.0.1", 0), Spoolman)
        self.server.ledger = []
        self.port = self.server.server_port
        thread = threading.Thread(target=self.server.serve_forever, args=(0.05,), daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join, 2)
        self.addCleanup(self.server.shutdown)

    def run_stage(self, stage):
        result = subprocess.run([sys.executable, __file__, str(SOURCES), "worker",
                                 stage, self.path, str(self.port)],
                                capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0 if stage in ("recover", "shutdown") else CRASH,
                         result.stderr)
        if stage == "recover":
            return json.loads(result.stdout)

    def scenario(self, stage, first, held, second=3):
        self.run_stage(stage)
        for _ in range(2):
            status = self.run_stage("recover")
            self.assertTrue(status["afc_storage_ok"])
            self.assertEqual(status["afc_inflight_mm"], {})
            self.assertEqual(status["pending_reports"], [])
            self.assertEqual(status["afc_unassigned_mm"], {"extruder1": 1})
            self.assertEqual(status["afc_uncertain_mm"], {"1": 7} if held else {})
            expected = [("/api/v1/spool/1/use", 7)] if first else []
            self.assertEqual(self.server.ledger, expected + [("/api/v1/spool/2/use", second)])

    def test_clean_close_flushes_last_sample(self):
        self.scenario("shutdown", True, False, 5)

    def test_offline_checkpoint(self):
        self.scenario("offline", True, False)

    def test_interrupted_before_send(self):
        self.scenario("before-put", False, True)

    def test_interrupted_after_server_accepted(self):
        self.scenario("after-put", True, True)

    def test_interrupted_after_commit(self):
        self.scenario("committed", True, False)

    def test_disk_failure_and_recovery(self):
        r = setup(self.path, self.port, "disk")
        m = r.moon

        async def check():
            await m.component_init()
            r.select(0)
            r.move(7)
            m.ws_connected = True
            with patch.object(m._usage, "_store", side_effect=sqlite3.OperationalError), \
                    self.assertLogs(level="ERROR"):
                await m.report_extrusion(0)
            self.assertTrue(m._usage.failed)
            self.assertEqual(m.pending_reports, {1: 7})
            self.assertFalse(self.server.ledger)
            await m.report_extrusion(5)
            self.assertEqual(self.server.ledger, [("/api/v1/spool/1/use", 7)])
            await m.close()

        asyncio.run(check())

    def test_cancel_during_put_preserves_new_samples(self):
        r = setup(self.path, self.port, "cancel")
        m = r.moon

        async def check():
            await m.component_init()
            r.select(0)
            r.move(7)
            m.ws_connected = True
            started = asyncio.Event()

            async def stalled(**kwargs):
                started.set()
                await asyncio.Event().wait()

            m.http_client.request = stalled
            task = asyncio.create_task(m.report_extrusion(0))
            await asyncio.wait_for(started.wait(), timeout=3)
            r.move(9)
            await m._usage.tick(1)
            await m.report_extrusion(2)
            self.assertEqual(m._usage.flight, {1: 7})
            self.assertEqual(m.pending_reports, {1: 2})
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            await m.close()

        with self.assertLogs(level="WARNING"):
            asyncio.run(check())
        status = self.run_stage("recover")
        self.assertEqual(status["afc_uncertain_mm"], {"1": 7})
        self.assertEqual(self.server.ledger, [("/api/v1/spool/1/use", 2)])

    def test_http_failure_persists_without_retry(self):
        r = setup(self.path, self.port, "error")
        m = r.moon

        async def check():
            await m.component_init()
            r.select(0)
            r.move(7)
            m.ws_connected = True
            m.http_client.request = AsyncMock(return_value=Mock(status_code=404))
            await m.report_extrusion(0)
            self.assertIsNone(m.spool_id)
            await m.close()

        with self.assertLogs(level="WARNING"):
            asyncio.run(check())
        status = self.run_stage("recover")
        self.assertEqual(status["afc_uncertain_mm"], {"1": 7})
        self.assertFalse(self.server.ledger)

    def test_wrong_target_or_corrupt_data(self):
        self.run_stage("shutdown")
        for target in (self.port + 1, self.port):
            if target == self.port:
                with sqlite3.connect(self.path) as db:
                    db.execute("UPDATE afc_usage_v1 SET payload='invalid'")
                db.close()
            journal = setup(self.path, target, "recover").moon._usage
            with self.assertRaises(ValueError):
                asyncio.run(journal.start())
            self.assertFalse(journal.ready)
            asyncio.run(journal.close())
        self.assertFalse(self.server.ledger)


if __name__ == "__main__":
    sim.original, sim.patched = sim.sources(SOURCES)
    if sys.argv[1:2] == ["worker"]:
        stage, path, port = sys.argv[2:]
        asyncio.run(worker(setup(path, int(port), stage), stage))
    else:
        unittest.main()
