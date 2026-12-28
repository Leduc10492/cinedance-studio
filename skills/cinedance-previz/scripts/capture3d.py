"""Offline review and export. Use system Chromium and FFmpeg, no driver or npm install."""

import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import tempfile
import time
from http.server import BaseHTTPRequestHandler, HTTPServer


def chrome():
    for path in [
        os.environ.get("CHROME"),
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        "google-chrome",
        "chromium",
        "chromium-browser",
        "chrome",
        "chrome-headless-shell",
    ]:
        if path and shutil.which(path):
            return path
    raise ValueError("找不到 Chrome / Chromium。可用 CHROME 指定路径，或只生成离线 HTML。")


def launch(browser, directory, url):
    return subprocess.Popen(
        [
            browser,
            "--headless=new",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-background-networking",
            "--disable-extensions",
            "--disable-sync",
            "--no-proxy-server",
            "--use-angle=swiftshader",
            "--enable-unsafe-swiftshader",
            "--window-size=1440,900",
            "--user-data-dir=" + str(directory),
            url,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def render(page, stage):
    browser = chrome()
    encoder = shutil.which("ffmpeg")
    if not encoder:
        raise ValueError("MP4 导出需要 FFmpeg")
    frame = stage["frame"]
    total = round(stage["dur"] * frame["fps"])
    if not total:
        raise ValueError("clip is shorter than one frame")
    data = page.read_bytes()
    base = page.name[: -len(".3d.html")]
    token = secrets.token_hex(18)
    origin = ""
    stills = {}
    for shot in stage["shots"]:
        a = max(0, int(shot["start"] * frame["fps"] + 0.999999))
        b = min(total - 1, int(shot["end"] * frame["fps"] + 0.999999) - 1)
        if b < a:
            raise ValueError("shot too short for chosen fps: " + shot["id"])
        for i, suf in [(a, "start"), ((a + b + 1) // 2, "mid"), (b, "end")]:
            stills.setdefault(i, []).append(shot["id"] + "-" + suf + ".png")

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.path.split("?")[0] != "/" + token:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            prefix = "/" + token + "/"
            if self.headers.get("Origin") != origin or not self.path.startswith(prefix):
                self.send_error(403)
                return
            key = self.path[len(prefix) :]
            self.connection.settimeout(10)
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 < n <= 32 * 1024 * 1024:
                self.send_error(413)
                return
            buf = self.rfile.read(n)
            if key == "error":
                session["error"] = buf[:512].decode(errors="replace")
            elif key == "plan" and mode == "inspect":
                session["plan"] = json.loads(buf)
            elif key == str(session["count"]) and mode == "render" and buf.startswith(b"\x89PNG"):
                try:
                    ff.stdin.write(buf)
                except BrokenPipeError:
                    session["error"] = "FFmpeg stopped before the last frame"
                for file in stills.get(session["count"], []):
                    (dest / file).write_bytes(buf)
                session["count"] += 1
            else:
                self.send_error(400)
                return
            self.send_response(204)
            self.end_headers()

    session = dict(count=0)
    with (
        tempfile.TemporaryDirectory(dir=page.parent, prefix=".render-") as tmp,
        HTTPServer(("127.0.0.1", 0), Handler) as server,
    ):
        origin = "http://127.0.0.1:" + str(server.server_port)
        server.timeout = 0.4
        dest = Path(tmp) / "results"
        dest.mkdir()
        movie = dest / (base + ".mp4")
        ff = None
        try:
            for mode in ("inspect", "render"):
                if mode == "render":
                    ff = subprocess.Popen(
                        [
                            encoder,
                            "-v",
                            "error",
                            "-nostdin",
                            "-f",
                            "image2pipe",
                            "-framerate",
                            str(frame["fps"]),
                            "-vcodec",
                            "png",
                            "-i",
                            "-",
                            "-an",
                            "-c:v",
                            "libx264",
                            "-crf",
                            "16",
                            "-preset",
                            "fast",
                            "-pix_fmt",
                            "yuv420p",
                            "-movflags",
                            "+faststart",
                            str(movie),
                        ],
                        stdin=subprocess.PIPE,
                    )
                url = origin + "/" + token + "?token=" + token + "&" + mode + "=1"
                proc = launch(browser, Path(tmp) / mode, url + ("&export=1" if mode == "render" else ""))
                try:
                    deadline = time.monotonic() + 50
                    while True:
                        count = session["count"]
                        server.handle_request()
                        if "error" in session:
                            raise ValueError(session["error"])
                        if (mode == "inspect" and "plan" in session) or session["count"] == total:
                            break
                        if count != session["count"]:
                            deadline = time.monotonic() + 50
                        if proc.poll() is not None or time.monotonic() > deadline:
                            raise ValueError(f"Chrome {mode} stopped or timed out at frame {count}")
                finally:
                    proc.terminate()
                    try:
                        proc.wait(timeout=6)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait()
            ff.stdin.close()
            if ff.wait(timeout=60) or not movie.stat().st_size:
                raise ValueError("FFmpeg could not encode preview")
            plan = session["plan"]
            if plan["source"] != stage["source"]:
                raise ValueError("camera plan version mismatch")
            plan["frames"] = total
            (dest / (base + ".cameras.json")).write_text(
                json.dumps(plan, ensure_ascii=False, indent=2) + "\n"
            )
            target = page.parent / (base + ".frames")
            target.mkdir(exist_ok=True)
            for f in dest.iterdir():
                f.replace((target if f.suffix == ".png" else page.parent) / f.name)
            for row in plan["shots"]:
                if row["warnings"]:
                    print("PREVIZ CHECK", row["id"], row["warnings"])
            print("  movie:   ", page.parent / movie.name, total, "frames")
        finally:
            if ff and ff.poll() is None:
                ff.kill()
                ff.wait()
