"""Persistent local TTS worker server."""

import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
os.environ.setdefault("OMP_NUM_THREADS", "1")

from TTS.api import TTS

_MODEL_CACHE: dict[str, TTS] = {}
_MODEL_LOCK = threading.Lock()
_INFERENCE_LOCK = threading.Lock()


def _get_model(model_name: str) -> TTS:
    with _MODEL_LOCK:
        model = _MODEL_CACHE.get(model_name)
        if model is None:
            model = TTS(model_name)
            _MODEL_CACHE[model_name] = model
        return model


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        return

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        raw_body = self.rfile.read(length) if length else b"{}"
        return json.loads(raw_body.decode("utf-8"))

    def _send_json(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self._send_json({"ok": True, "loaded_models": sorted(_MODEL_CACHE)})
            return
        self._send_json({"ok": False, "error": "Not found"}, status=404)

    def do_POST(self):
        try:
            if self.path == "/preload":
                payload = self._read_json()
                model_name = payload["model"]
                _get_model(model_name)
                self._send_json({"ok": True, "loaded": model_name})
                return

            if self.path == "/synthesize":
                payload = self._read_json()
                model_name = payload["model"]
                text = payload["text"]
                speaker_wav = payload["speaker_wav"]
                language = payload.get("language", "en")
                output_path = payload["output_path"]

                model = _get_model(model_name)
                with _INFERENCE_LOCK:
                    model.tts_to_file(
                        text=text,
                        speaker_wav=speaker_wav,
                        language=language,
                        file_path=output_path,
                    )

                self._send_json({"ok": True, "output_path": output_path})
                return

            self._send_json({"ok": False, "error": "Not found"}, status=404)
        except Exception as exc:
            self._send_json({"ok": False, "error": str(exc)}, status=500)


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("Usage: tts_worker_server.py <port>")

    port = int(sys.argv[1])
    server = ThreadingHTTPServer(("127.0.0.1", port), _Handler)
    server.daemon_threads = True
    server.serve_forever()


if __name__ == "__main__":
    main()
