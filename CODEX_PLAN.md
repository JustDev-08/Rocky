# Rocky Voice GUI - Current Implementation Plan

## Project Overview

A Python desktop GUI app that:

1. Takes user text input
2. Transforms it into Rocky-speak via an OpenRouter free LLM
3. Lets the user edit the Rocky text before speech
4. Previews generated speech through normal speakers
5. Speaks through Rocky's cloned voice via XTTS v2 / YourTTS
6. Routes synthesized audio to a virtual microphone

## Architecture

```text
[Input Text]
    -> [OpenRouter Nemotron Free LLM]
    -> [Editable Rocky Text]
    -> [Preview Sound] -> system speakers
    -> [Speak via Rocky Voice] -> TTS -> WAV -> virtual mic
```

## File Structure

```text
rocky_gui/
|- main.py
|- config.py
|- llm_transform.py
|- rule_transform.py
|- tts_engine.py
|- tts_worker_server.py
|- virtual_mic.py
|- gui/
|  |- __init__.py
|  |- app_window.py
|  |- settings_panel.py
|- requirements.txt
|- README.md
```

## Module Notes

### `config.py`

- Stores config under `~/.rocky_say`
- Uses `~/.rocky_say/config.json`
- Defines:
  - `OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"`
  - `OPENROUTER_MODEL = "nvidia/nemotron-3-super-120b-a12b:free"`
  - `REFERENCE_WAV`
  - default voice model and speed

### `llm_transform.py`

- Sends Rocky transform requests to OpenRouter
- Uses model `nvidia/nemotron-3-super-120b-a12b:free`
- Applies the Rocky system prompt
- Falls back to `rule_transform.rocky_transform()` if:
  - API key is missing
  - API request fails
  - API response is invalid

### `rule_transform.py`

- Keeps the rule-based Rocky fallback

### `tts_engine.py`

- Generates audio with `yourtts` or `xtts`
- Keeps a warm local worker for lower YourTTS latency
- Applies speed changes through `ffmpeg`
- Falls back safely if the warm worker is unavailable

### `tts_worker_server.py`

- Background local HTTP worker
- Keeps TTS models loaded in memory
- Reduces repeat synthesis latency

### `virtual_mic.py`

- Lists output devices
- Auto-detects likely virtual mic devices
- Plays preview audio to system speakers
- Plays speech audio to the selected or auto-detected virtual mic

### `gui/app_window.py`

- Main CustomTkinter window
- Background threads for:
  - text transform
  - preview generation and playback
  - speak generation and playback
- Editable Rocky text area
- Preview button
- Speak button
- Audio cache to avoid regenerating identical clips

### `gui/settings_panel.py`

Fields:

- OpenRouter API Key
- Voice Model
- Playback Speed
- Output Device

## Runtime Behavior

- `Transform to Rocky-speak`
  - calls the pinned OpenRouter Nemotron free model
  - falls back to rule-based Rocky text on failure
- `Preview Sound`
  - generates or reuses cached audio
  - plays through normal speakers
- `Speak via Rocky Voice`
  - generates or reuses cached audio
  - routes to selected or detected virtual mic

## Error Handling

| Scenario | Behavior |
|---|---|
| OpenRouter API key missing | Falls back to rule-based transform |
| OpenRouter request fails | Falls back to rule-based transform |
| Reference WAV missing | Shows file-missing error |
| TTS setup missing | Shows TTS setup error |
| No virtual mic found | Uses system default output |
| Audio playback fails | Shows playback error |

## Current Branch Goal

Branch: `free-llm`

Purpose:

- Remove DeepSeek usage
- Use OpenRouter with the pinned NVIDIA Nemotron free model
- Keep the app functional without an API key via rule fallback
- Preserve preview, editable text, and lower-latency TTS behavior
