"""FTXUI FetchContent downloads retry transient HTTP errors and fail closed."""

from __future__ import annotations

import hashlib
import os
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Dict, List, Optional


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "cmake" / "download_url_with_retry.cmake"
PAYLOAD = b"t81-ftxui-retry-fixture\n"
PAYLOAD_SHA256 = hashlib.sha256(PAYLOAD).hexdigest()


class _ArchiveHandler(BaseHTTPRequestHandler):
    hits: Dict[str, int] = {}
    script: Dict[str, List[object]] = {}

    def log_message(self, format: str, *args: object) -> None:
        return

    def do_GET(self) -> None:  # noqa: N802
        path = self.path
        type(self).hits[path] = type(self).hits.get(path, 0) + 1
        planned = type(self).script.get(path, [("ok", PAYLOAD)])
        index = min(type(self).hits[path] - 1, len(planned) - 1)
        action = planned[index]
        kind = action[0]
        if kind == "status":
            self.send_error(int(action[1]))
            return
        body = action[1] if len(action) > 1 else PAYLOAD
        assert isinstance(body, (bytes, bytearray))
        self.send_response(200)
        self.send_header("Content-Type", "application/gzip")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class DownloadUrlWithRetryTests(unittest.TestCase):
    def setUp(self) -> None:
        _ArchiveHandler.hits = {}
        _ArchiveHandler.script = {}
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), _ArchiveHandler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        host, port = self._server.server_address[:2]
        self.base = f"http://{host}:{port}"

    def tearDown(self) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=5)

    def _run(
        self,
        dest: Path,
        url: str,
        *,
        fallback: Optional[str] = None,
        sha256: str = PAYLOAD_SHA256,
        attempts: str = "3",
    ) -> subprocess.CompletedProcess[str]:
        cmake = os.environ.get("CMAKE", "cmake")
        cmd = [
            cmake,
            f"-DT81_DOWNLOAD_URL={url}",
            f"-DT81_DOWNLOAD_DEST={dest}",
            f"-DT81_DOWNLOAD_SHA256={sha256}",
            f"-DT81_DOWNLOAD_ATTEMPTS={attempts}",
            "-DT81_DOWNLOAD_DELAY_SECONDS=0",
            "-DT81_DOWNLOAD_TIMEOUT=10",
            "-DT81_DOWNLOAD_INACTIVITY_TIMEOUT=10",
            "-P",
            str(SCRIPT),
        ]
        if fallback:
            cmd.insert(-2, f"-DT81_DOWNLOAD_URL_FALLBACK={fallback}")
        return subprocess.run(cmd, check=False, capture_output=True, text=True)

    def test_retries_transient_504_then_succeeds(self) -> None:
        _ArchiveHandler.script = {
            "/archive.tar.gz": [("status", 504), ("status", 504), ("ok", PAYLOAD)]
        }
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "archive.tar.gz"
            result = self._run(dest, f"{self.base}/archive.tar.gz")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(dest.read_bytes(), PAYLOAD)
            self.assertGreaterEqual(_ArchiveHandler.hits["/archive.tar.gz"], 3)

    def test_uses_fallback_url_after_primary_504(self) -> None:
        _ArchiveHandler.script = {
            "/primary.tar.gz": [("status", 504)],
            "/fallback.tar.gz": [("ok", PAYLOAD)],
        }
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "archive.tar.gz"
            result = self._run(
                dest,
                f"{self.base}/primary.tar.gz",
                fallback=f"{self.base}/fallback.tar.gz",
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(dest.read_bytes(), PAYLOAD)
            self.assertGreaterEqual(_ArchiveHandler.hits["/primary.tar.gz"], 1)
            self.assertGreaterEqual(_ArchiveHandler.hits["/fallback.tar.gz"], 1)

    def test_persistent_504_fails_closed(self) -> None:
        _ArchiveHandler.script = {"/archive.tar.gz": [("status", 504)]}
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "archive.tar.gz"
            result = self._run(dest, f"{self.base}/archive.tar.gz", attempts="2")
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(dest.exists())
            combined = result.stdout + result.stderr
            self.assertIn("Failed to download", combined)

    def test_hash_mismatch_fails_closed(self) -> None:
        _ArchiveHandler.script = {"/archive.tar.gz": [("ok", b"tampered\n")]}
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "archive.tar.gz"
            result = self._run(dest, f"{self.base}/archive.tar.gz", attempts="2")
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(dest.exists())
            combined = result.stdout + result.stderr
            self.assertIn("SHA-256 mismatch", combined)

    def test_cached_matching_archive_skips_network(self) -> None:
        _ArchiveHandler.script = {"/archive.tar.gz": [("status", 504)]}
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "archive.tar.gz"
            dest.write_bytes(PAYLOAD)
            result = self._run(dest, f"{self.base}/archive.tar.gz")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(_ArchiveHandler.hits.get("/archive.tar.gz", 0), 0)
            self.assertEqual(dest.read_bytes(), PAYLOAD)


if __name__ == "__main__":
    unittest.main()
