"""Lightweight Gemini API client reading credentials safely from environment."""

import json
import os
import re
from pathlib import Path
import requests


ENV_PATH = Path(__file__).resolve().parent / ".env"
DEFAULT_MODELS = ("gemini-flash-latest", "gemini-flash-lite-latest")


def load_api_key() -> str:
    """Load GEMINI_API_KEY from environment, falling back to local .env if present."""
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if key:
        return key
    if ENV_PATH.exists():
        for raw_line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, value = line.split("=", 1)
            if name.strip() in ("GEMINI_API_KEY", "API_KEY") and value.strip():
                return value.strip().strip('"').strip("'")
    return ""


def _extract_json_block(text: str) -> dict:
    """Parse JSON from a raw Gemini response, tolerating markdown code fences."""
    cleaned = text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


def call_gemini_json(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.7,
    timeout: int = 45,
) -> tuple[dict | None, str | None]:
    """Call Gemini v1beta generateContent and return (parsed_json, error_message)."""
    api_key = load_api_key()
    if not api_key:
        return None, "Missing GEMINI_API_KEY environment variable."

    payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {
            "temperature": temperature,
            "responseMimeType": "application/json",
        },
    }
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": api_key,
    }

    last_error = "Gemini API request failed"
    for model in DEFAULT_MODELS:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent"
        )
        try:
            resp = requests.post(url, json=payload, headers=headers, timeout=timeout)
            if resp.status_code == 200:
                data = resp.json()
                parts = (
                    data.get("candidates", [{}])[0]
                    .get("content", {})
                    .get("parts", [])
                )
                raw_text = "".join(p.get("text", "") for p in parts)
                return _extract_json_block(raw_text), None
            err_msg = resp.text[:300].replace(api_key, "[REDACTED]")
            last_error = f"HTTP {resp.status_code} from {model}: {err_msg}"
        except Exception as exc:
            last_error = f"{type(exc).__name__}: {str(exc).replace(api_key, '[REDACTED]')}"

    return None, last_error
