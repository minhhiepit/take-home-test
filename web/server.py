from __future__ import annotations

import json
import logging
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.chat import OptiBotChat
from src.config import load_settings

WEB_DIR = Path(__file__).resolve().parent
MAX_QUESTION_CHARS = 500
logger = logging.getLogger("web")


def make_handler(bot: OptiBotChat):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status: int, payload: dict) -> None:
            self._send(status, json.dumps(payload).encode("utf-8"), "application/json; charset=utf-8")

        def do_GET(self) -> None:
            if self.path in ("/", "/chat.html"):
                self._send(200, (WEB_DIR / "chat.html").read_bytes(), "text/html; charset=utf-8")
            else:
                self._json(404, {"error": "Not found"})

        def do_POST(self) -> None:
            if self.path != "/api/chat":
                self._json(404, {"error": "Not found"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                data = json.loads(self.rfile.read(min(length, 4096)) or b"{}")
                question = str(data.get("question", "")).strip()
            except (ValueError, json.JSONDecodeError):
                self._json(400, {"error": "Invalid request"})
                return
            if not question:
                self._json(400, {"error": "Please enter a question."})
                return
            if len(question) > MAX_QUESTION_CHARS:
                self._json(400, {"error": f"Question too long (max {MAX_QUESTION_CHARS} characters)."})
                return
            try:
                self._json(200, {"answer": bot.ask(question)})
            except Exception:
                logger.exception("Chat request failed")
                self._json(500, {"error": "The bot could not answer right now. Please try again."})

        def log_message(self, fmt: str, *args) -> None:
            logger.info("%s - %s", self.address_string(), fmt % args)

    return Handler


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-7s | %(message)s")
    settings = load_settings(require_api_key=True)
    bot = OptiBotChat(settings)
    port = int(os.getenv("PORT", "8000"))
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(bot))
    print(f"Open http://127.0.0.1:{port}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
