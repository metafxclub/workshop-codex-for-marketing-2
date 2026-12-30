"""Loopback-only gallery with single-range GET and HEAD for browser media seeking."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit
import webbrowser

ASSETS = Path(__file__).resolve().parents[1] / "assets"
TYPES = {
    ".html": "text/html; charset=utf-8", ".jpg": "image/jpeg", ".mp4": "video/mp4",
    ".srt": "application/x-subrip", ".ttf": "font/ttf", ".mp3": "audio/mpeg",
    ".flac": "audio/flac",
}


def byte_range(header, size):
    """Return inclusive offsets. This server does not support multipart responses."""
    match = re.fullmatch(r"bytes=([0-9]*)-([0-9]*)", header.strip(), re.IGNORECASE)
    if not match or not size:
        raise ValueError("Invalid range")
    left, right = match.groups()
    if not left:
        length = int(right)
        if length == 0:
            raise ValueError("Empty suffix")
        return max(0, size-length), size-1
    start = int(left)
    end = min(int(right), size-1) if right else size-1
    if start > end:
        raise ValueError("Unsatisfiable range")
    return start, end


class View(SimpleHTTPRequestHandler):
    def send_head(self):
        # Do not delegate to the directory-serving implementation, even for missing paths.
        try:
            rel = unquote(urlsplit(self.path).path, errors="strict")
            if rel == "/":
                self.send_response(302)
                self.send_header("Location", "/gallery/menu.html")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return None
            if (not rel.startswith("/") or any(c in rel for c in ("\\", ":", "\x00"))
                    or any(s in ("", ".", "..") for s in rel[1:].split("/"))):
                raise ValueError("Unsafe path")
            path = (ASSETS/rel[1:]).resolve()
            if not path.is_relative_to(ASSETS) or path.suffix not in TYPES or not path.is_file():
                raise ValueError("Unknown asset")
            stream = path.open("rb")
        except (OSError, ValueError, RuntimeError):
            self.send_error(404)
            return None

        try:
            info = os.fstat(stream.fileno())
            size = info.st_size
            modified = self.date_time_string(info.st_mtime)
            ranges = self.headers.get_all("Range", [])
            if self.headers.get("If-Range", modified) != modified:
                ranges = []  # A stale validator needs the full file.
            start, end = 0, size-1
            if ranges:
                try:
                    start, end = byte_range(",".join(ranges), size)
                except ValueError:
                    stream.close()
                    self.send_response(416)
                    self.send_header("Accept-Ranges", "bytes")
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return None
                stream.seek(start)
            self.remaining = end-start+1
            self.send_response(206 if ranges else 200)
            self.send_header("Content-Type", TYPES[path.suffix])
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(self.remaining))
            self.send_header("Last-Modified", modified)
            if ranges:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.end_headers()
            return stream
        except Exception:
            stream.close()
            raise

    def copyfile(self, source, outputfile):
        # Browsers routinely cancel the previous GET when the playback position changes.
        try:
            while self.remaining:
                block = source.read(min(self.remaining, 128*1024))
                if not block:
                    break
                outputfile.write(block)
                self.remaining -= len(block)
        except ConnectionError:
            pass


def create_server():
    return ThreadingHTTPServer(("127.0.0.1", 0), View)


if __name__ == "__main__":
    with create_server() as server:
        url = f"http://127.0.0.1:{server.server_port}/gallery/menu.html"
        print(url, flush=True)
        if "--open" in sys.argv:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
