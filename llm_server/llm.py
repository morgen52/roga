import json
import os
import time
from typing import Any, Dict

import requests


MODEL_MAPPING = {
    "dev-gpt-41-longco-2025-04-14": "openai/gpt-4.1",
    "dev-gpt-4o-gg": "openai/gpt-4o",
    "dev-o3-2025-04-16": "openai/o3",
    "dev-gpt-5-reasoning": "openai/gpt-5",
    "dev-anthropic-claude-sonnet-4-0": "anthropic/claude-sonnet-4",
}


def map_model_to_openrouter(model_name: str) -> str:
    override = os.getenv("OPENROUTER_MODEL_OVERRIDE", "").strip()
    if override:
        return override
    return MODEL_MAPPING.get(model_name, model_name)


def _debug_io_enabled() -> bool:
    return os.getenv("LLM_SERVER_DEBUG_IO", "0").strip() == "1"


def _append_usage_stats(response: Dict[str, Any]) -> None:
    if not _debug_io_enabled():
        return

    usage = response.get("usage", {})
    prompt_tokens = int(usage.get("prompt_tokens", 0))
    completion_tokens = int(usage.get("completion_tokens", 0))
    total_tokens = int(usage.get("total_tokens", 0))

    usage_path = "test_usage_stats.json"
    if os.path.exists(usage_path):
        with open(usage_path, "r", encoding="utf-8") as f:
            cur_usage = json.load(f)
    else:
        cur_usage = {
            "steps": 0,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
        }

    cur_usage["steps"] += 1
    cur_usage["prompt_tokens"] += prompt_tokens
    cur_usage["completion_tokens"] += completion_tokens
    cur_usage["total_tokens"] += total_tokens

    with open(usage_path, "w", encoding="utf-8") as f:
        json.dump(cur_usage, f, indent=4, ensure_ascii=False)


def inference(msg: Dict[str, Any], model_name: str = "dev-gpt-4o-mini-2024-07-18") -> Dict[str, Any]:
    provider = os.getenv("LLM_PROVIDER", "openrouter").strip().lower()
    if provider != "openrouter":
        raise ValueError(
            f"Unsupported LLM_PROVIDER={provider}. This camera-ready artifact supports openrouter only."
        )

    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        raise ValueError("OPENROUTER_API_KEY is not set.")

    endpoint = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1/chat/completions").strip()
    app_name = os.getenv("OPENROUTER_APP_NAME", "ROGA-CameraReady")
    referer = os.getenv("OPENROUTER_HTTP_REFERER", "http://localhost")

    payload = dict(msg)
    payload["model"] = map_model_to_openrouter(model_name)

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
        "HTTP-Referer": referer,
        "X-Title": app_name,
    }

    timeout_sec = int(os.getenv("OPENROUTER_TIMEOUT_SEC", "180"))
    retry_count = int(os.getenv("OPENROUTER_RETRY_COUNT", "3"))

    for attempt in range(retry_count):
        try:
            resp = requests.post(endpoint, json=payload, headers=headers, timeout=timeout_sec)
            if resp.status_code == 429 and attempt < retry_count - 1:
                time.sleep(2 * (attempt + 1))
                continue

            if resp.status_code >= 400:
                raise RuntimeError(
                    f"OpenRouter request failed ({resp.status_code}): {resp.text[:500]}"
                )

            response = resp.json()
            if _debug_io_enabled():
                with open("test_response.json", "w", encoding="utf-8") as f:
                    json.dump(response, f, indent=2, ensure_ascii=False)

            _append_usage_stats(response)
            return response

        except requests.RequestException as e:
            if attempt >= retry_count - 1:
                raise RuntimeError(f"OpenRouter request exception: {e}") from e
            time.sleep(2 * (attempt + 1))

    raise RuntimeError("OpenRouter request failed after retries.")
