"""LLM adapter (primary google-genai + fallback provider) with 429/timeout retry."""

from __future__ import annotations

import base64
import time
from dataclasses import dataclass
from typing import Any, Callable, Optional

import requests

from src.config import (
    FALLBACK_MODEL,
    FALLBACK_PROVIDER,
    GROQ_MODEL,
    LLM_TIMEOUT_SEC,
    OPENROUTER_MODEL,
    PRIMARY_MODEL,
    get_secret,
)


class LLMError(RuntimeError):
    """Raised when an LLM call fails."""

    def __init__(self, message: str, retryable: bool = False):
        super().__init__(message)
        self.retryable = retryable


@dataclass
class LLMResponse:
    text: str
    model_used: str
    used_fallback: bool = False


def _is_retryable_exception(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(
        tok in msg
        for tok in ("429", "resource_exhausted", "rate limit", "timeout", "timed out", "503", "504")
    )


class GeminiAdapter:
    """Official google-genai SDK adapter for vision+JSON and text generation."""

    def __init__(self, model_name: str = PRIMARY_MODEL, api_key: Optional[str] = None):
        self.model_name = model_name
        self._api_key = api_key

    def generate(
        self,
        prompt: str,
        image_bytes: Optional[bytes] = None,
        json_mode: bool = False,
        timeout: float = LLM_TIMEOUT_SEC,
    ) -> str:
        api_key = self._api_key or get_secret("GEMINI_API_KEY")
        if not api_key:
            raise LLMError("GEMINI_API_KEY is not configured.", retryable=True)

        from google import genai  # type: ignore
        from google.genai import types  # type: ignore

        client = genai.Client(api_key=api_key)
        contents: Any
        if image_bytes is not None:
            contents = [
                types.Part.from_bytes(data=image_bytes, mime_type="image/jpeg"),
                prompt,
            ]
        else:
            contents = prompt

        config_kwargs: dict[str, Any] = {}
        if json_mode:
            config_kwargs["response_mime_type"] = "application/json"

        config = types.GenerateContentConfig(**config_kwargs) if config_kwargs else None

        try:
            response = client.models.generate_content(
                model=self.model_name,
                contents=contents,
                config=config,
            )
            text = getattr(response, "text", None)
            if not text:
                raise LLMError("Empty response from Gemini model", retryable=True)
            return text
        except LLMError:
            raise
        except Exception as exc:
            raise LLMError(str(exc), retryable=_is_retryable_exception(exc)) from exc


class OpenAICompatibleFallbackAdapter:
    """Fallback adapter for Groq or OpenRouter free-tier endpoints behind the same interface."""

    def __init__(self, provider: str = FALLBACK_PROVIDER, model_name: Optional[str] = None):
        self.provider = provider.lower()
        if self.provider == "groq":
            self.endpoint = "https://api.groq.com/openai/v1/chat/completions"
            self.secret_key = "GROQ_API_KEY"
            self.model_name = model_name or GROQ_MODEL
        else:
            self.endpoint = "https://openrouter.ai/api/v1/chat/completions"
            self.secret_key = "OPENROUTER_API_KEY"
            self.model_name = model_name or OPENROUTER_MODEL

    def generate(
        self,
        prompt: str,
        image_bytes: Optional[bytes] = None,
        json_mode: bool = False,
        timeout: float = LLM_TIMEOUT_SEC,
    ) -> str:
        api_key = get_secret(self.secret_key)
        if not api_key:
            raise LLMError(f"{self.secret_key} is not configured.", retryable=False)

        content: Any
        if image_bytes is not None:
            b64 = base64.b64encode(image_bytes).decode("ascii")
            content = [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
            ]
        else:
            content = prompt

        payload: dict[str, Any] = {
            "model": self.model_name,
            "messages": [{"role": "user", "content": content}],
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        try:
            resp = requests.post(self.endpoint, json=payload, headers=headers, timeout=timeout)
            resp.raise_for_status()
            data = resp.json()
            text = data["choices"][0]["message"]["content"]
            if not text:
                raise LLMError("Empty fallback response", retryable=False)
            return text
        except Exception as exc:
            raise LLMError(f"Fallback provider error: {exc}", retryable=False) from exc


def build_fallback_adapter() -> Any:
    provider = FALLBACK_PROVIDER.lower()
    if provider in {"groq", "openrouter"}:
        key_name = "GROQ_API_KEY" if provider == "groq" else "OPENROUTER_API_KEY"
        if get_secret(key_name):
            return OpenAICompatibleFallbackAdapter(provider=provider)
    return GeminiAdapter(model_name=FALLBACK_MODEL)


def call_with_retry_and_fallback(
    prompt: str,
    image_bytes: Optional[bytes] = None,
    json_mode: bool = False,
    primary_adapter: Optional[Any] = None,
    fallback_adapter: Optional[Any] = None,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> LLMResponse:
    """Call primary LLM; on 429/timeout retry once with backoff, then route to fallback adapter."""
    primary = primary_adapter or GeminiAdapter(model_name=PRIMARY_MODEL)
    fallback = fallback_adapter or build_fallback_adapter()

    last_error: Optional[Exception] = None
    for attempt in range(2):
        try:
            txt = primary.generate(prompt=prompt, image_bytes=image_bytes, json_mode=json_mode)
            return LLMResponse(text=txt, model_used=getattr(primary, "model_name", PRIMARY_MODEL), used_fallback=False)
        except Exception as exc:
            last_error = exc
            retryable = getattr(exc, "retryable", False) or _is_retryable_exception(exc)
            if attempt == 0 and retryable:
                sleep_fn(1.5)
                continue
            break

    # Primary exhausted -> try fallback adapter
    try:
        txt = fallback.generate(prompt=prompt, image_bytes=image_bytes, json_mode=json_mode)
        return LLMResponse(
            text=txt,
            model_used=getattr(fallback, "model_name", FALLBACK_MODEL),
            used_fallback=True,
        )
    except Exception as fb_exc:
        raise LLMError(f"Primary failed ({last_error}); fallback failed ({fb_exc})") from fb_exc
