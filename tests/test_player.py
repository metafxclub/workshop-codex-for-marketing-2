"""Exercise the real loopback handler with tiny local fixtures, no installed plugin or media required."""
from http.client import HTTPConnection
from pathlib import Path
import sys
import tempfile
from threading import Thread
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"plugins"/"workshop-codex-for-marketing-2"/"skills"/"workshop-2"/"scripts"))
import gallery_server as player


class Player(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        assets = root/"assets"
        for name in ("gallery", "samples", "voices"):
            (assets/name).mkdir(parents=True)
        (assets/"gallery/menu.html").write_bytes(b"menu")
        (assets/"gallery/settings.json").write_bytes(b"hidden")
        (assets/"gallery/A.jpg").write_bytes(b"preview")
        (assets/"samples/A.mp4").write_bytes(b"0123456789")
        (assets/"samples/empty.mp4").touch()
        (assets/"voices/voice.mp3").write_bytes(b"abcdefgh")
        (assets/"voices/voice.flac").write_bytes(bytes(range(256))*1024)
        (root/"outside.html").write_bytes(b"private")
        cls.escape = assets/"gallery/link.html"
        try:
            cls.escape.symlink_to(root/"outside.html")
        except OSError:  # Symlink creation may require elevated privileges on Windows.
            pass
        for target, attr, replacement in [(player, "ASSETS", assets),
                                          (player.View, "log_message", lambda *args: None)]:
            p = patch.object(target, attr, replacement)
            p.start()
            cls.addClassCleanup(p.stop)
        cls.server = player.create_server()
        cls.addClassCleanup(cls.server.server_close)
        thread = Thread(target=cls.server.serve_forever, kwargs={"poll_interval":.03}, daemon=True)
        thread.start()
        cls.addClassCleanup(thread.join, 2)
        cls.addClassCleanup(cls.server.shutdown)

    def request(self, path, span=None, method="GET", **headers):
        conn = HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        try:
            if span is not None:
                headers["Range"] = span
            conn.request(method, path, headers=headers)
            response = conn.getresponse()
            return response.status, response.headers, response.read()
        finally:
            conn.close()

    def test_loopback_redirect_and_assets(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        status, headers, body = self.request("/")
        self.assertEqual((status, headers["Location"], body), (302, "/gallery/menu.html", b""))
        for path, mime, data in [("/gallery/menu.html", "text/html", b"menu"),
                                  ("/gallery/A.jpg?cache=0", "image/jpeg", b"preview"),
                                  ("/samples/A.mp4", "video/mp4", b"0123456789"),
                                  ("/voices/voice.mp3", "audio/mpeg", b"abcdefgh"),
                                  ("/samples/empty.mp4", "video/mp4", b"")]:
            status, headers, body = self.request(path)
            self.assertEqual((status, headers.get_content_type(), body), (200, mime, data))
            self.assertEqual(headers["Content-Length"], str(len(data)))
            self.assertEqual(headers["Accept-Ranges"], "bytes")
            self.assertNotIn("Content-Range", headers)

    def test_seeking(self):
        for span, data, bounds in [("bytes=0-0", b"0", "0-0"), ("bytes=2-5", b"2345", "2-5"),
                                   ("bytes=7-", b"789", "7-9"), ("bytes=-2", b"89", "8-9"),
                                   ("bytes=-100", b"0123456789", "0-9"), ("bytes=8-60", b"89", "8-9")]:
            with self.subTest(span=span):
                status, headers, body = self.request("/samples/A.mp4", span)
                self.assertEqual((status, body), (206, data))
                self.assertEqual(headers["Content-Range"], f"bytes {bounds}/10")
                self.assertEqual(headers["Content-Length"], str(len(data)))
        self.assertEqual(self.request("/voices/voice.mp3", "bytes=2-3")[2], b"cd")
        status, headers, body = self.request("/voices/voice.flac", "bytes=7-162000")
        self.assertEqual((status, headers.get_content_type()), (206, "audio/flac"))
        self.assertEqual(body, (bytes(range(256))*1024)[7:162001])

    def test_head_and_stale_validator(self):
        for span, expected, length in [(None, 200, "10"), ("bytes=3-5", 206, "3"), ("bytes=10-", 416, "0")]:
            status, headers, body = self.request("/samples/A.mp4", span, method="HEAD")
            self.assertEqual((status, headers["Content-Length"], body), (expected, length, b""))
        status, _, body = self.request("/samples/A.mp4", "bytes=3-5", **{"If-Range": '"stale"'})
        self.assertEqual((status, body), (200, b"0123456789"))

    def test_invalid_ranges(self):
        for span in ("bytes=10-", "bytes=-0", "bytes=-", "bytes=4-2", "bytes=bad",
                     "bytes=0-1,3-4", "bytes=-1-2", "bytes=1-2junk"):
            with self.subTest(span=span):
                status, headers, body = self.request("/samples/A.mp4", span)
                self.assertEqual((status, headers["Content-Range"], body), (416, "bytes */10", b""))
        self.assertEqual(self.request("/samples/empty.mp4", "bytes=0-")[0], 416)

    def test_no_directory_or_outside_access(self):
        for path in ("/gallery/", "/samples", "/gallery/settings.json", "/%2e%2e/outside.html",
                     "/gallery/../../outside.html", "/gallery/%5c..%5coutside.html", "/missing.mp4"):
            self.assertEqual(self.request(path, "bytes=0-2")[0], 404, path)
        if self.escape.is_symlink():
            self.assertEqual(self.request("/gallery/link.html")[0], 404)


if __name__ == "__main__":
    unittest.main()
