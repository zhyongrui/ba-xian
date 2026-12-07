#!/usr/bin/env python3
import fcntl
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit


ROOT = Path(os.environ.get("BAXIAN_SITE_ROOT", "/var/www/baxian-site"))
SKILL_PATH = ROOT / "skill" / "SKILL.md"
COUNT_PATH = Path(os.environ.get("BAXIAN_COUNT_PATH", "/var/lib/baxian/download-count"))
PORT = int(os.environ.get("BAXIAN_COUNTER_PORT", "4180"))


def current_count():
    try:
        fd = os.open(COUNT_PATH, os.O_RDONLY)
    except FileNotFoundError:
        return 0
    try:
        fcntl.flock(fd, fcntl.LOCK_SH)
        raw = os.read(fd, 64)
        return int(raw.decode("ascii").strip() or "0")
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


def record_download():
    COUNT_PATH.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(COUNT_PATH, os.O_CREAT | os.O_RDWR, 0o640)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        os.lseek(fd, 0, os.SEEK_SET)
        raw = os.read(fd, 64)
        count = int(raw.decode("ascii").strip() or "0") + 1
        os.lseek(fd, 0, os.SEEK_SET)
        os.ftruncate(fd, 0)
        os.write(fd, str(count).encode("ascii"))
        os.fsync(fd)
        return count
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


def request_origin(handler):
    proto = handler.headers.get("X-Forwarded-Proto", "https").split(",")[0].strip() or "https"
    host = handler.headers.get("X-Forwarded-Host") or handler.headers.get("Host") or "localhost"
    host = host.split(",")[0].strip()
    return f"{proto}://{host}".rstrip("/")


def install_document(origin):
    prompt = (
        f"请为当前 Agent 安装八仙：读取 {origin}/skill/package-manifest.json 中的 files 清单，"
        f"逐项下载 {origin}/skill/<相对路径> 并保留子目录，安装到个人 skills/baxian/。"
        "不要访问 GitHub。完成后告诉我如何调用。"
    )
    return {
        "name": "八仙",
        "description": "八仙多 Agent 调度 skill。先问用哪种模式：不差钱、过日子或讨生活，再确认交付，然后按 Agent、模型和推理强度派活。",
        "prompt": prompt,
        "skill": f"{origin}/skill/SKILL.md",
    }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, _format, *_args):
        return

    def handle_error(self, _request, _client_address):
        return

    def send_body(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_HEAD(self):
        self.handle_get()

    def do_GET(self):
        self.handle_get()

    def handle_get(self):
        path = urlsplit(self.path).path
        if path == "/skill/SKILL.md":
            try:
                body = SKILL_PATH.read_bytes()
            except OSError:
                self.send_body(404, "text/plain; charset=utf-8", b"Not found\n")
                return

            if self.command == "GET":
                try:
                    record_download()
                except (OSError, ValueError):
                    pass
            self.send_body(200, "text/markdown; charset=utf-8", body)
            return

        if path == "/api/download-count":
            body = json.dumps({"count": current_count()}, separators=(",", ":")).encode("utf-8")
            self.send_body(200, "application/json; charset=utf-8", body)
            return

        if path == "/install.json":
            body = (json.dumps(install_document(request_origin(self)), ensure_ascii=False, indent=2) + "\n").encode("utf-8")
            self.send_body(200, "application/json; charset=utf-8", body)
            return

        self.send_body(404, "text/plain; charset=utf-8", b"Not found\n")


ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
