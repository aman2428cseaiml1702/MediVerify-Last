"""Call Gemini or a configured local language-model API."""

import json
import logging
import os
import re
from urllib.error import HTTPError
from urllib.request import Request, urlopen


log = logging.getLogger(__name__)


def _gemini_failure(error):
    try:
        details = json.loads(error.read(8192)).get("error", {}).get("details", [])
        reasons = {detail.get("reason") for detail in details if isinstance(detail, dict)}
    except (OSError, ValueError, TypeError, AttributeError):
        reasons = set()
    if reasons & {"API_KEY_INVALID", "API_KEY_EXPIRED", "API_KEY_SERVICE_BLOCKED"} or error.code == 401:
        return "Gemini rejected the API key. Check that the key is valid and allowed to use the Gemini API."
    return {
        400: "Gemini rejected the request (HTTP 400). Check that your key and project are enabled for the Gemini API.",
        403: "Gemini denied access (HTTP 403). Check your key restrictions and project permissions.",
        404: "Gemini could not find the requested model (HTTP 404). Your project may lack access to it.",
        429: "Gemini returned a rate or quota limit (HTTP 429). Check your project's Gemini usage and quota.",
        503: "Gemini is temporarily unavailable (HTTP 503). Try again in a moment.",
    }.get(error.code, f"Gemini returned HTTP {error.code}. Try again or check your Gemini project.")


def _llm_json(instructions, data, *, gemini_key="", diagnostics=None):
    if not gemini_key:
        return _request_llm_json(instructions, data)

    primary = os.getenv("FACT_CHECK_GEMINI_MODEL") or "gemini-3.5-flash-lite"
    fallback = "gemini-3.1-flash-lite" if primary != "gemini-3.1-flash-lite" else "gemini-3.5-flash-lite"
    for model in (primary, fallback):
        issues = []
        result = _request_llm_json(
            instructions, data, gemini_key=gemini_key, model=model, diagnostics=issues,
        )
        if result:
            return result
        if not issues or issues[-1][0] not in {404, 500, 502, 503, 504}:
            break
    if diagnostics is not None:
        diagnostics.extend(message for _, message in issues)
    return {}


def _request_llm_json(instructions, data, *, gemini_key="", model="", diagnostics=None):
    headers = {"Content-Type": "application/json"}
    user_text = json.dumps(data, ensure_ascii=False)
    if gemini_key:
        if not re.fullmatch(r"gemini-[a-z0-9.-]+", model):
            diagnostics.append((None, "The configured Gemini model name is invalid."))
            return {}
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        headers["x-goog-api-key"] = gemini_key
        payload = {
            "systemInstruction": {"parts": [{"text": instructions}]},
            "contents": [{"role": "user", "parts": [{"text": user_text}]}],
            "generationConfig": {"maxOutputTokens": 2400, "responseMimeType": "application/json"},
        }
    else:
        base_url = os.getenv("FACT_CHECK_LLM_BASE_URL")
        model = os.getenv("FACT_CHECK_LLM_MODEL")
        if not base_url or not model:
            return {}
        url = f"{base_url.rstrip('/')}/chat/completions"
        if key := os.getenv("FACT_CHECK_LLM_API_KEY"):
            headers["Authorization"] = f"Bearer {key}"
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": instructions},
                {"role": "user", "content": user_text},
            ],
            "temperature": 0,
            "max_tokens": 700,
        }

    try:
        request = Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
        with urlopen(request, timeout=30) as response:
            result = json.load(response)
        if gemini_key:
            parts = result["candidates"][0]["content"]["parts"]
            content = "".join(part.get("text", "") for part in parts if not part.get("thought")).strip()
        else:
            content = result["choices"][0]["message"]["content"].strip()
        content = re.sub(r"^\x60\x60\x60(?:json)?\s*|\s*\x60\x60\x60$", "", content, flags=re.IGNORECASE)
        result = json.loads(content)
        return result if isinstance(result, dict) else {}
    except HTTPError as exc:
        log.warning("Claim LLM returned HTTP %s", exc.code)
        if gemini_key and diagnostics is not None:
            diagnostics.append((exc.code, _gemini_failure(exc)))
        exc.close()
    except OSError as exc:
        log.warning("Claim LLM connection failed (%s)", type(exc).__name__)
        if gemini_key and diagnostics is not None:
            diagnostics.append((None, "The app could not connect to Gemini or the request timed out."))
    except (ValueError, TypeError, AttributeError, KeyError, IndexError):
        log.warning("Claim LLM response could not be parsed")
        if gemini_key and diagnostics is not None:
            diagnostics.append((None, "Gemini returned an empty or unreadable response."))
    return {}


def _text(result, field, limit):
    value = result.get(field)
    return " ".join(value.split())[:limit] if isinstance(value, str) else ""
