"""Rocky Voice GUI - Configuration."""

import json
import os

ROCKY_DIR = os.path.expanduser("~/.rocky_say")
VENV_DIR = os.path.join(ROCKY_DIR, "venv")
REFERENCE_WAV = os.path.join(ROCKY_DIR, "rocky_training_audio_scrubbed.wav")
RVC_MODEL = os.path.join(ROCKY_DIR, "rocky_voice.pth")
SERVER_PORT = 59720
CONFIG_FILE = os.path.join(ROCKY_DIR, "config.json")

OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_MODEL = "nvidia/nemotron-3-super-120b-a12b:free"

DEFAULT_MODEL = "yourtts"
DEFAULT_SPEED = 1.5
DEFAULT_CONFIG = {
    "api_key": "",
    "model": DEFAULT_MODEL,
    "speed": DEFAULT_SPEED,
    "device_index": None,
}

if not os.path.exists(REFERENCE_WAV):
    alt_reference = os.path.expanduser(
        "~/Downloads/hail_mary_audio/output/rocky_training_audio_scrubbed.wav"
    )
    if os.path.exists(alt_reference):
        REFERENCE_WAV = alt_reference


def load_config() -> dict:
    os.makedirs(ROCKY_DIR, exist_ok=True)
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, encoding="utf-8") as config_file:
                loaded = json.load(config_file)
            return {
                **DEFAULT_CONFIG,
                **loaded,
            }
        except Exception:
            pass
    return DEFAULT_CONFIG.copy()


def save_config(cfg: dict) -> None:
    os.makedirs(ROCKY_DIR, exist_ok=True)
    with open(CONFIG_FILE, "w", encoding="utf-8") as config_file:
        json.dump(cfg, config_file, indent=2)
