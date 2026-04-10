# Rocky Voice GUI

A desktop GUI app to speak like Rocky, the Eridian alien from *Project Hail Mary*.

## Workflow

```text
Input Text  ->  [OpenRouter Free LLM]  ->  Rocky-speak Text
                                            |
                                 [XTTS v2 / YourTTS]
                                            |
                                 WAV -> Virtual Microphone
```

## Prerequisites

These must already be set up from the original `rocky_say` tool:

```bash
# 1. Rocky TTS venv
python3.11 -m venv ~/.rocky_say/venv
source ~/.rocky_say/venv/bin/activate
pip install TTS 'transformers==4.44.0' 'torch==2.5.1' 'torchaudio==2.5.1'
deactivate

# 2. Rocky voice reference audio
mkdir -p ~/.rocky_say
curl -L -o ~/.rocky_say/rocky_training_audio_scrubbed.wav \
    https://pedramamini.com/dropbox/rocky_training_audio_scrubbed.wav

# 3. ffmpeg
brew install ffmpeg          # macOS
sudo apt install ffmpeg      # Linux
```

## Virtual Mic Setup

**macOS - BlackHole**

```bash
brew install blackhole-2ch
```

Then in System Settings -> Sound -> Output -> select `BlackHole 2ch`.

**Windows - VB-Audio Virtual Cable**

Download from [vb-audio.com/Cable](https://vb-audio.com/Cable/).

**Linux - PulseAudio null sink**

```bash
pactl load-module module-null-sink sink_name=VirtualMic
```

## Install and Run

```bash
pip install -r requirements.txt
python main.py
```

## Configuration

On first launch, click `Settings` to:

- Paste your OpenRouter API key from [openrouter.ai](https://openrouter.ai/)
- Choose voice model: `yourtts` (recommended), `xtts`, or `rvc`
- Set playback speed (default `1.5x`)
- Select output device (auto-detects virtual mic)

Config is saved to `~/.rocky_say/config.json`.

## Keyboard Shortcuts

| Shortcut | Action |
|---|---|
| `Ctrl+Enter` | Transform text |
| `Ctrl+Shift+Enter` | Speak |

## How the LLM Transform Works

The app sends the transform prompt to OpenRouter's free router (`openrouter/free`), which routes the request to an available free model. That model receives a detailed Rocky-speak system prompt so the output keeps Rocky's clipped grammar, repeated emphasis, and `, question?` phrasing.

If the API key is missing or the API is unreachable, the app falls back to the original rule-based `rocky_transform()` automatically.
