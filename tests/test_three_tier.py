import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
import api
import policy
import web

VALID = {"rma":"RMA-1001","kind":"general","condition":"sealed","age":5}
SECOND = {"rma":"RMA-1002","kind":"battery","condition":"damaged","age":5}

class ThreeTier(unittest.TestCase):
    def start(self, handler, port=0, upstream=None):
        server = ThreadingHTTPServer(("127.0.0.1", port), handler)
        server.api_port = upstream
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        return server, worker

    def stop(self, pair):
        pair[0].shutdown()
        pair[0].server_close()
        pair[1].join(3)

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        original = api.DB
        self.addCleanup(setattr, api, "DB", original)
        api.DB = Path(self.folder.name) / "test.sqlite3"
        api.initialize()
        self.backend = self.start(api.API)
        self.addCleanup(lambda: self.stop(self.backend))
        self.frontend = self.start(web.Web, upstream=self.backend[0].server_port)
        self.addCleanup(lambda: self.stop(self.frontend))

    def call(self, path, data=None, origin=True):
        port = self.frontend[0].server_port
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
        try:
            headers = {"Content-Type":"application/json"}
            headers["Origin"] = f"http://127.0.0.1:{port}" if origin else "https://example.invalid"
            conn.request("GET" if data is None else "POST", path,
                         None if data is None else json.dumps(data), headers)
            response = conn.getresponse()
            raw = response.read()
            content = json.loads(raw) if "application/json" in response.getheader("Content-Type", "") else raw.decode()
            return response.status, content, response.getheader("Content-Security-Policy")
        finally:
            conn.close()

    def test_browser_and_api_policy_persist_after_restart(self):
        self.assertEqual(self.call("/")[0], 200)
        self.assertIn("frame-ancestors 'none'", self.call("/")[2])
        self.assertEqual(self.call("/api/config")[1]["title"], policy.TITLE)
        good = dict(VALID)
        if good.get("sha256", "") is None:
            good["sha256"] = next(f["default"] for f in policy.FIELDS if f["name"] == "sha256")
        self.assertEqual(self.call("/api/records", good)[1]["outcome"], "restock")
        self.assertEqual(self.call("/api/records", SECOND)[1]["outcome"], "quarantine")
        self.stop(self.backend)
        self.backend = self.start(api.API)
        self.frontend[0].api_port = self.backend[0].server_port
        status, records, _ = self.call("/api/records")
        self.assertEqual(status, 200)
        self.assertEqual([r["outcome"] for r in records], ["quarantine", "restock"])

    def test_rejects_untrusted_inputs(self):
        self.assertEqual(self.call("/api/records", VALID, origin=False)[0], 403)
        self.assertEqual(self.call("/api/records", {"oversized": "x" * 4096})[0], 413)
        self.assertEqual(self.call("/api/records", {"unexpected": "field"})[0], 422)
        self.assertEqual(self.call("/var/evidence.sqlite3")[0], 404)
        self.assertEqual(self.call("/api/records")[1], [])
