"""Rocky Voice GUI - LLM-powered Rocky-speak transform via OpenRouter."""

import json
import urllib.error
import urllib.request

from config import OPENROUTER_API_URL, OPENROUTER_MODEL
from rule_transform import rocky_transform

ROCKY_SYSTEM_PROMPT = """You are a text style transformer. Your job is to rewrite English text into "Rocky-speak" - the distinctive speech patterns of Rocky, the Eridian alien from Andy Weir's novel "Project Hail Mary."

Rocky learned English by analyzing patterns and has a unique, alien way of speaking. Transform the given text following these rules exactly:

GRAMMAR RULES:
- Drop ALL articles: remove "a", "an", "the" everywhere
- Drop auxiliaries mid-sentence: remove "is", "are", "was", "were", "will", "would", "should", "could", "do", "does", "did", "has", "have", "had", "am" (but keep them at sentence start if needed for clarity)
- No contractions ever - expand them all (don't -> no, can't -> no can, won't -> no will, I'm -> I, you're -> you, it's -> it, that's -> that)
- Negatives: "don't/doesn't/didn't" -> "no", "can't/cannot" -> "no can", "won't" -> "no will"

VOCABULARY RULES:
- "going to" -> remove it entirely (just use the verb)
- "want to" -> "want", "need to" -> "need", "have to" -> "must", "try to" -> "try"
- "a lot of" / "lots of" -> "many"
- "really" -> "very", "extremely" / "incredibly" -> "very very"
- "however" -> "but", "therefore" -> "so", "furthermore" -> "also"
- "approximately" / "regarding" / "concerning" -> "about"
- Remove filler: "basically", "actually", "literally", "you know", "to be honest", "kind of", "sort of"
- "goodbye" -> "See you later. But I no see you later"

EMPHASIS (triple repetition for strong emotions):
- amazing/wonderful/incredible/fantastic -> "amaze amaze amaze"
- excellent/great -> "good good good"
- terrible/awful/horrible -> "bad bad bad"
- happy/excited -> "happy happy happy"
- sad/upset -> "sad sad sad"
- angry/furious -> "angry angry angry"
- confused -> "confuse confuse confuse"
- scared/afraid -> "scared scared scared"
- dangerous -> "danger danger danger"
- absolutely/definitely/certainly -> "yes yes yes"
- impossible -> "no can. No no no"

QUESTIONS:
- All questions end with ", question?" instead of "?"
- Example: "What do you mean?" -> "What mean, question?"

STYLE GOAL:
Rocky speaks with total sincerity and no social pleasantries. He is direct, logical, and curious. Each sentence should feel like an alien who learned English from scratch - functional but alien-structured. Keep the meaning but strip all unnecessary words.

Return ONLY the transformed Rocky-speak text. No explanation, no quotes, no preamble."""


def llm_transform(text: str, api_key: str) -> tuple[str, str]:
    """
    Transform text to Rocky-speak using OpenRouter's free router.
    Returns (transformed_text, source) where source is "llm" or "rule".
    Falls back to rule-based if API call fails.
    """
    if not api_key or not api_key.strip():
        return rocky_transform(text), "rule"

    payload = json.dumps(
        {
            "model": OPENROUTER_MODEL,
            "messages": [
                {"role": "system", "content": ROCKY_SYSTEM_PROMPT},
                {"role": "user", "content": text},
            ],
            "temperature": 0.7,
            "max_tokens": 512,
        }
    ).encode("utf-8")

    request = urllib.request.Request(
        OPENROUTER_API_URL,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key.strip()}",
            "HTTP-Referer": "https://rocky-voice.local",
            "X-OpenRouter-Title": "Rocky Voice",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            data = json.loads(response.read().decode("utf-8"))
            result = _extract_message_text(data).strip()
            if result.startswith('"') and result.endswith('"'):
                result = result[1:-1]
            if result:
                return result, "llm"
            print("[OpenRouter] Empty content received, using rule fallback")
    except urllib.error.HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="ignore")
        print(f"[OpenRouter] HTTP {exc.code}: {error_body[:200]}")
    except urllib.error.URLError as exc:
        print(f"[OpenRouter] URL error: {exc.reason}")
    except Exception as exc:
        print(f"[OpenRouter] Unexpected error: {exc}")

    return rocky_transform(text), "rule"


def _extract_message_text(data: dict) -> str:
    choices = data.get("choices") or []
    if not choices:
        return ""

    message = choices[0].get("message") or {}
    content = message.get("content")

    if isinstance(content, str):
        return content

    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
                continue
            if isinstance(item, dict):
                text_value = item.get("text")
                if isinstance(text_value, str):
                    parts.append(text_value)
        return "\n".join(part for part in parts if part)

    return ""
