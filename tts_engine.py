"""Rocky Voice GUI - TTS audio generation (XTTS v2 / YourTTS)."""

import atexit
import importlib.util
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from config import REFERENCE_WAV, SERVER_PORT, VENV_DIR

WORKER_STARTUP_TIMEOUT = 60.0
WORKER_REQUEST_TIMEOUT = 600.0

_WORKER_LOCK = threading.Lock()
_WORKER_PROCESS: subprocess.Popen | None = None
_WORKER_PORT: int | None = None


def _get_python() -> str:
    candidates = [
        os.path.join(VENV_DIR, "Scripts", "python.exe"),
        os.path.join(VENV_DIR, "bin", "python3"),
        os.path.join(VENV_DIR, "bin", "python"),
    ]
    for candidate in candidates:
        if os.path.exists(candidate):
            return candidate

    if importlib.util.find_spec("TTS"):
        return sys.executable

    raise RuntimeError("Rocky TTS venv missing - run setup")


def generate_audio(text: str, model: str = "yourtts", speed: float = 1.5) -> bytes | None:
    """Generate WAV bytes for the given Rocky-style text."""
    if not text or not text.strip():
        return None
    if not os.path.exists(REFERENCE_WAV):
        raise FileNotFoundError(
            f"Voice reference WAV not found at:\n{REFERENCE_WAV}\n\n"
            "Download from: https://pedramamini.com/dropbox/rocky_training_audio_scrubbed.wav"
        )
    if model not in {"yourtts", "xtts", "rvc"}:
        raise ValueError(f"Unsupported voice model: {model}")

    wav = None
    if model == "yourtts":
        wav = _generate_yourtts(text)
    elif model == "rvc":
        wav = _generate_xtts_server(text) or _generate_xtts_standalone(text)
    else:
        wav = _generate_xtts_server(text) or _generate_xtts_standalone(text)

    if not wav:
        return None

    if speed != 1.0:
        wav = _apply_speed(wav, speed)

    return wav


def preload_model(model: str = "yourtts") -> None:
    """Warm the persistent local TTS worker for the selected model."""
    if model not in {"yourtts", "xtts", "rvc"}:
        raise ValueError(f"Unsupported voice model: {model}")
    _post_worker(
        "/preload",
        {"model": _resolve_model_name(model)},
        timeout=WORKER_STARTUP_TIMEOUT,
    )


def _resolve_model_name(model: str) -> str:
    if model == "yourtts":
        return "tts_models/multilingual/multi-dataset/your_tts"
    if model in {"xtts", "rvc"}:
        return "tts_models/multilingual/multi-dataset/xtts_v2"
    raise ValueError(f"Unsupported voice model: {model}")


def _generate_yourtts(text: str) -> bytes | None:
    model_name = _resolve_model_name("yourtts")
    try:
        return _generate_via_worker(model_name, text)
    except Exception:
        return _generate_with_subprocess(model_name, text)


def _generate_xtts_server(text: str) -> bytes | None:
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{SERVER_PORT}/health", timeout=1)
    except Exception:
        return None

    payload = json.dumps({"text": text}).encode("utf-8")
    req = urllib.request.Request(
        f"http://127.0.0.1:{SERVER_PORT}",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as response:
            return response.read()
    except Exception:
        return None


def _generate_xtts_standalone(text: str) -> bytes | None:
    model_name = _resolve_model_name("xtts")
    try:
        return _generate_via_worker(model_name, text)
    except Exception:
        return _generate_with_subprocess(model_name, text)


def _generate_via_worker(model_name: str, text: str) -> bytes | None:
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_file:
        output_path = temp_file.name

    try:
        _post_worker(
            "/synthesize",
            {
                "model": model_name,
                "text": text,
                "speaker_wav": REFERENCE_WAV,
                "language": "en",
                "output_path": output_path,
            },
            timeout=WORKER_REQUEST_TIMEOUT,
        )
        return _read_and_delete(output_path)
    finally:
        if os.path.exists(output_path):
            os.unlink(output_path)


def _generate_with_subprocess(model_name: str, text: str) -> bytes | None:
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_file:
        output_path = temp_file.name

    script = f"""
import os
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
os.environ["OMP_NUM_THREADS"] = "1"
from TTS.api import TTS
tts = TTS({model_name!r})
tts.tts_to_file(text={text!r}, speaker_wav={REFERENCE_WAV!r}, language="en", file_path={output_path!r})
"""
    _run_tts_subprocess(script, output_path)
    return _read_and_delete(output_path)


def _apply_speed(wav_data: bytes, speed: float) -> bytes:
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_file:
        temp_file.write(wav_data)
        input_path = temp_file.name
    output_path = input_path + ".speed.wav"

    ffmpeg_candidates = _get_ffmpeg_candidates()

    try:
        for ffmpeg in ffmpeg_candidates:
            if not ffmpeg:
                continue
            try:
                result = subprocess.run(
                    [ffmpeg, "-y", "-i", input_path, "-filter:a", f"atempo={speed}", output_path],
                    capture_output=True,
                )
            except FileNotFoundError:
                continue
            if result.returncode == 0:
                sped_up = _read_and_delete(output_path)
                return sped_up or wav_data
    finally:
        if os.path.exists(input_path):
            os.unlink(input_path)
        if os.path.exists(output_path):
            os.unlink(output_path)

    return wav_data


def _get_ffmpeg_candidates() -> list[str]:
    candidates = [
        shutil.which("ffmpeg"),
        "/opt/homebrew/bin/ffmpeg",
        "/usr/local/bin/ffmpeg",
    ]

    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        winget_root = Path(local_app_data) / "Microsoft" / "WinGet" / "Packages"
        candidates.extend(
            str(path)
            for path in winget_root.glob("Gyan.FFmpeg*/ffmpeg-*/bin/ffmpeg.exe")
        )

    seen = set()
    unique_candidates = []
    for candidate in candidates:
        if candidate and candidate not in seen:
            seen.add(candidate)
            unique_candidates.append(candidate)
    return unique_candidates


def _pick_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _worker_script_path() -> str:
    return str(Path(__file__).with_name("tts_worker_server.py"))


def _worker_url() -> str:
    if _WORKER_PORT is None:
        raise RuntimeError("Persistent TTS worker not initialized")
    return f"http://127.0.0.1:{_WORKER_PORT}"


def _ensure_worker() -> None:
    global _WORKER_PROCESS, _WORKER_PORT

    with _WORKER_LOCK:
        if _WORKER_PROCESS and _WORKER_PROCESS.poll() is None and _WORKER_PORT and _worker_is_healthy():
            return

        _shutdown_worker_locked()
        _WORKER_PORT = _pick_free_port()

        popen_kwargs = {
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
            "stdin": subprocess.DEVNULL,
        }
        if os.name == "nt":
            popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)

        _WORKER_PROCESS = subprocess.Popen(
            [_get_python(), _worker_script_path(), str(_WORKER_PORT)],
            **popen_kwargs,
        )

    deadline = time.time() + WORKER_STARTUP_TIMEOUT
    while time.time() < deadline:
        process = _WORKER_PROCESS
        if process is None:
            break
        if process.poll() is not None:
            break
        if _worker_is_healthy():
            return
        time.sleep(0.25)

    with _WORKER_LOCK:
        _shutdown_worker_locked()
    raise RuntimeError("Persistent TTS worker failed to start")


def _worker_is_healthy() -> bool:
    if _WORKER_PORT is None:
        return False

    try:
        with urllib.request.urlopen(f"{_worker_url()}/health", timeout=1) as response:
            data = json.loads(response.read().decode("utf-8"))
            return bool(data.get("ok"))
    except Exception:
        return False


def _post_worker(path: str, payload: dict, timeout: float) -> dict:
    last_error = None

    for attempt in range(2):
        try:
            _ensure_worker()
            req = urllib.request.Request(
                f"{_worker_url()}{path}",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as response:
                data = json.loads(response.read().decode("utf-8"))
            if not data.get("ok"):
                raise RuntimeError(data.get("error", "Persistent TTS worker request failed"))
            return data
        except (urllib.error.URLError, TimeoutError, RuntimeError) as exc:
            last_error = exc
            with _WORKER_LOCK:
                _shutdown_worker_locked()
            if attempt == 1:
                break

    raise RuntimeError(f"Persistent TTS worker unavailable: {last_error}")


def _run_tts_subprocess(script: str, output_path: str) -> None:
    python = _get_python()
    result = subprocess.run(
        [python, "-c", script],
        capture_output=True,
        text=True,
    )
    if result.returncode == 0 and os.path.exists(output_path) and os.path.getsize(output_path) > 0:
        return

    stderr = (result.stderr or "").strip()
    stdout = (result.stdout or "").strip()
    details = stderr or stdout or "unknown TTS error"
    raise RuntimeError(f"TTS generation failed: {details[:400]}")


def _read_and_delete(path: str) -> bytes | None:
    try:
        if os.path.exists(path) and os.path.getsize(path) > 0:
            with open(path, "rb") as output_file:
                return output_file.read()
        return None
    finally:
        if os.path.exists(path):
            os.unlink(path)


def _shutdown_worker_locked() -> None:
    global _WORKER_PROCESS, _WORKER_PORT

    process = _WORKER_PROCESS
    _WORKER_PROCESS = None
    _WORKER_PORT = None

    if not process:
        return

    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def shutdown_worker() -> None:
    with _WORKER_LOCK:
        _shutdown_worker_locked()


atexit.register(shutdown_worker)
