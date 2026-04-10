"""Rocky Voice GUI - Route audio to virtual microphone device."""

import io
import wave

try:
    import numpy as np
except ImportError:
    np = None

try:
    import sounddevice as sd
except ImportError:
    sd = None

SOUNDDEVICE_AVAILABLE = np is not None and sd is not None

VIRTUAL_MIC_KEYWORDS = [
    "blackhole",
    "cable input",
    "virtual",
    "pulse",
    "null sink",
    "vb-audio",
    "vbcable",
    "loopback",
    "soundflower",
]


def list_output_devices() -> list[dict]:
    """Return list of output-capable audio devices."""
    if not SOUNDDEVICE_AVAILABLE:
        return []

    devices = []
    try:
        for index, device in enumerate(sd.query_devices()):
            if device["max_output_channels"] > 0:
                devices.append(
                    {
                        "index": index,
                        "name": device["name"],
                        "channels": device["max_output_channels"],
                        "samplerate": int(device["default_samplerate"]),
                    }
                )
    except Exception:
        return []
    return devices


def find_virtual_mic() -> int | None:
    """Auto-detect virtual mic device index by name keywords."""
    for device in list_output_devices():
        name_lower = device["name"].lower()
        if any(keyword in name_lower for keyword in VIRTUAL_MIC_KEYWORDS):
            return device["index"]
    return None


def play_to_device(
    wav_bytes: bytes,
    device_index: int | None = None,
    prefer_virtual_mic: bool = True,
) -> int | None:
    """
    Decode WAV bytes and play to the specified device.
    If no device is selected, optionally prefer an auto-detected virtual mic.
    """
    if not SOUNDDEVICE_AVAILABLE:
        raise RuntimeError(
            "sounddevice / numpy not installed.\n"
            "Run: pip install sounddevice numpy"
        )

    with wave.open(io.BytesIO(wav_bytes), "rb") as wav_file:
        channels = wav_file.getnchannels()
        sample_width = wav_file.getsampwidth()
        sample_rate = wav_file.getframerate()
        raw_frames = wav_file.readframes(wav_file.getnframes())

    dtype_map = {1: np.uint8, 2: np.int16, 4: np.int32}
    dtype = dtype_map.get(sample_width, np.int16)
    audio = np.frombuffer(raw_frames, dtype=dtype)

    if channels > 1:
        audio = audio.reshape(-1, channels)

    if sample_width == 1:
        audio = (audio.astype(np.float32) - 128.0) / 128.0
    else:
        audio = audio.astype(np.float32) / float(np.iinfo(dtype).max)

    resolved_device = device_index
    if resolved_device is None and prefer_virtual_mic:
        resolved_device = find_virtual_mic()

    try:
        sd.play(audio, samplerate=sample_rate, device=resolved_device, blocking=True)
        sd.wait()
    except Exception as exc:
        raise RuntimeError(f"Audio playback failed: {exc}") from exc

    return resolved_device


def play_preview(wav_bytes: bytes) -> None:
    """Play audio to the normal system output for local preview."""
    play_to_device(wav_bytes, device_index=None, prefer_virtual_mic=False)


def get_device_name(device_index: int | None) -> str:
    if device_index is None:
        return "System Default"
    if not SOUNDDEVICE_AVAILABLE:
        return f"Device #{device_index}"
    try:
        return sd.query_devices(device_index)["name"]
    except Exception:
        return f"Device #{device_index}"
