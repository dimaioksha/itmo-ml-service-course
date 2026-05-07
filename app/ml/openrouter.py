from __future__ import annotations

from typing import Any

import httpx

from app.config import settings


class OpenRouterError(RuntimeError):
    pass


def predict_llm(payload: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    if not settings.openrouter_api_key:
        raise OpenRouterError(
            "OpenRouter не сконфигурирован: задайте OPENROUTER_API_KEY в .env"
        )

    prompt = payload.get("prompt")
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("payload.prompt обязателен и должен быть непустой строкой")

    system_prompt = config.get("system_prompt") or "You are a helpful assistant."
    model_name = config.get("model") or settings.openrouter_default_model
    max_tokens = int(config.get("max_tokens") or 512)
    temperature = float(config.get("temperature") if config.get("temperature") is not None else 0.7)

    body = {
        "model": model_name,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    headers = {
        "Authorization": f"Bearer {settings.openrouter_api_key}",
        "HTTP-Referer": "https://github.com/itmo-ml-service-course",
        "X-Title": settings.app_name,
        "Content-Type": "application/json",
    }

    try:
        response = httpx.post(
            f"{settings.openrouter_base_url.rstrip('/')}/chat/completions",
            json=body,
            headers=headers,
            timeout=settings.ml_prediction_timeout_seconds,
        )
    except httpx.HTTPError as exc:
        raise OpenRouterError(f"Ошибка сети OpenRouter: {exc}") from exc

    if response.status_code >= 400:
        raise OpenRouterError(
            f"OpenRouter вернул {response.status_code}: {response.text[:300]}"
        )

    data = response.json()
    choices = data.get("choices") or []
    if not choices:
        raise OpenRouterError("Пустой ответ от OpenRouter")

    answer = choices[0].get("message", {}).get("content", "")
    usage = data.get("usage") or {}
    return {
        "model": model_name,
        "answer": answer,
        "tokens": {
            "prompt": usage.get("prompt_tokens"),
            "completion": usage.get("completion_tokens"),
            "total": usage.get("total_tokens"),
        },
    }
