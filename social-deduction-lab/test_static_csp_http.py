"""Strict-CSP pure static HTTP smoke test for the simoneresearch.com /sim/lanternhold/ pack.

Serves ONLY the allowlisted files from last-ferry/static-data/astro-pack-manifest.json
with strict production CSP headers and zero /api/* endpoints.
"""

from contextlib import contextmanager
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread
import unittest
from urllib.error import HTTPError
from urllib.request import urlopen

REPO_ROOT = Path(__file__).resolve().parent.parent
LAST_FERRY = REPO_ROOT / "last-ferry"
MANIFEST_PATH = LAST_FERRY / "static-data" / "astro-pack-manifest.json"

MIME_MAP = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".svg": "image/svg+xml; charset=utf-8",
    ".json": "application/json; charset=utf-8",
}


@contextmanager
def strict_static_server():
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    allowlist = {entry["path"]: entry for entry in manifest["files"]}
    csp_header = manifest["csp_policy"]

    class StaticPackHandler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def do_GET(self):
            rel = self.path.split("?", 1)[0].lstrip("/")
            if not rel:
                rel = "index.html"
            if rel not in allowlist:
                body = b'{"error":"not found"}'
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Security-Policy", csp_header)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            file_path = LAST_FERRY / rel
            body = file_path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", MIME_MAP.get(file_path.suffix, "application/octet-stream"))
            self.send_header("Content-Security-Policy", csp_header)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    with ThreadingHTTPServer(("127.0.0.1", 0), StaticPackHandler) as httpd:
        worker = Thread(target=httpd.serve_forever)
        worker.start()
        try:
            yield f"http://127.0.0.1:{httpd.server_port}", manifest
        finally:
            httpd.shutdown()
            worker.join()


class StrictCspStaticPackHttpTests(unittest.TestCase):
    def test_every_allowlisted_file_serves_with_strict_csp_and_exact_sha256(self):
        with strict_static_server() as (base, manifest):
            self.assertGreaterEqual(manifest["file_count"], 38)
            for entry in manifest["files"]:
                rel = entry["path"]
                with urlopen(f"{base}/{rel}", timeout=10) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertEqual(resp.headers.get("Content-Security-Policy"), manifest["csp_policy"])
                    body = resp.read()
                self.assertEqual(len(body), entry["bytes"], msg=f"Byte count mismatch for {rel}")
                self.assertEqual(hashlib.sha256(body).hexdigest(), entry["sha256"], msg=f"SHA-256 mismatch for {rel}")

    def test_api_server_and_private_paths_return_404_in_static_pack(self):
        with strict_static_server() as (base, _manifest):
            for blocked in ("api/status", "api/decide", "api/fantasy", "server.py", "silas-fork.cjs", "experiments/silas-2335.json"):
                with self.subTest(blocked=blocked), self.assertRaises(HTTPError) as raised:
                    urlopen(f"{base}/{blocked}", timeout=10)
                self.assertEqual(raised.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
