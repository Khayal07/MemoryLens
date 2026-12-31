"""LLM chat client. Provider-agnostic and OpenAI-compatible (/chat/completions).

Tries providers in order (OpenAI primary, OpenRouter fallback), so if OpenAI
credit runs out or errors, search keeps working on the free model. Embeddings and
reranking are local and don't come through here."""

import time
from dataclasses import dataclass

import httpx
import structlog

from app.core.config import get_settings
from app.core.metrics import LLM_TOKENS

log = structlog.get_logger()

# Room for a dozen explained matches in Azerbaijani, and a ceiling on what a call can cost.
MAX_OUTPUT_TOKENS = 2000
TIMEOUT_SECONDS = 20.0
# A provider that didn't answer in time is skipped for this long. One search makes up to four
# calls after each other, and waiting every time would take longer than the host allows.
SKIP_SECONDS = 60.0


class LLMError(RuntimeError):
    pass


@dataclass(frozen=True)
class _Provider:
    name: str
    api_key: str
    model: str
    base_url: str


class LLMClient:
    def __init__(self, providers: list[_Provider] | None = None) -> None:
        self._providers = providers if providers is not None else self._build_providers()
        self._skip_until: dict[str, float] = {}

    @staticmethod
    def _build_providers() -> list[_Provider]:
        settings = get_settings()
        providers: list[_Provider] = []
        if settings.openai_api_key:
            providers.append(
                _Provider(
                    "openai",
                    settings.openai_api_key,
                    settings.openai_model,
                    settings.openai_base_url.rstrip("/"),
                )
            )
        if settings.openrouter_api_key and (settings.llm_fallback_enabled or not providers):
            providers.append(
                _Provider(
                    "openrouter",
                    settings.openrouter_api_key,
                    settings.openrouter_model,
                    settings.openrouter_base_url.rstrip("/"),
                )
            )
        return providers

    def complete_json(
        self, system: str, user: str, model: str | None = None
    ) -> str:
        """Send a chat completion requesting a JSON object; return the raw content.
        `model` overrides the primary (OpenAI) provider's model for this one call.
        """
        return self._complete(system, user, 0.2, json_object=True, model=model)

    def complete_text(self, system: str, user: str) -> str:
        """Send a chat completion expecting free-form text (e.g. a HyDE passage)."""
        return self._complete(system, user, 0.3, json_object=False)

    def _complete(
        self, system: str, user: str, temperature: float, json_object: bool,
        model: str | None = None,
    ) -> str:
        if not self._providers:
            raise LLMError("No LLM provider configured (set OPENAI_API_KEY or OPENROUTER_API_KEY)")

        last_error: Exception | None = None
        for provider in self._providers:
            if time.monotonic() < self._skip_until.get(provider.name, 0.0):
                last_error = last_error or LLMError(f"{provider.name} didn't answer in time before")
                continue
            try:
                return self._call(provider, system, user, temperature, json_object, model)
            except LLMError as exc:
                if isinstance(exc.__cause__, httpx.TimeoutException):
                    self._skip_until[provider.name] = time.monotonic() + SKIP_SECONDS
                last_error = exc
                log.warning("llm.provider_failed", provider=provider.name, error=str(exc))
        raise LLMError(f"All LLM providers failed: {last_error}")

    @staticmethod
    def _call(
        provider: _Provider,
        system: str,
        user: str,
        temperature: float,
        json_object: bool,
        model: str | None = None,
    ) -> str:
        # A per-call override only applies to OpenAI (the override ids are OpenAI
        # models); a fallback provider keeps its own model so failover still works.
        effective_model = model if (model and provider.name == "openai") else provider.model
        payload = {
            "model": effective_model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": temperature,
        }
        if provider.name == "openai":
            payload["max_completion_tokens"] = MAX_OUTPUT_TOKENS
            if not effective_model.startswith("gpt-4"):
                # Newer models think first unless told not to, which costs seconds and
                # tokens, and they refuse a temperature while thinking.
                payload["reasoning_effort"] = "none"
        else:
            payload["max_tokens"] = MAX_OUTPUT_TOKENS
        if json_object:
            payload["response_format"] = {"type": "json_object"}
        headers = {
            "Authorization": f"Bearer {provider.api_key}",
            "HTTP-Referer": "https://github.com/Khayal07/MemoryLens",
            "X-Title": "Misremember",
        }
        try:
            with httpx.Client(timeout=TIMEOUT_SECONDS) as client:
                resp = client.post(
                    f"{provider.base_url}/chat/completions", json=payload, headers=headers
                )
                resp.raise_for_status()
                data = resp.json()
            usage = data.get("usage") or {}
            tokens_in = usage.get("prompt_tokens") or 0
            tokens_out = usage.get("completion_tokens") or 0
            LLM_TOKENS.labels(effective_model, "input").inc(tokens_in)
            LLM_TOKENS.labels(effective_model, "output").inc(tokens_out)
            log.info(
                "llm.completed",
                provider=provider.name,
                model=effective_model,
                tokens_in=tokens_in,
                tokens_out=tokens_out,
            )
            content = data["choices"][0]["message"]["content"]
        except httpx.HTTPError as exc:
            raise LLMError(f"{provider.name} request failed: {exc}") from exc
        except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
            raise LLMError(f"{provider.name} sent an unexpected response") from exc
        if not isinstance(content, str) or not content.strip():
            raise LLMError(f"{provider.name} sent an empty answer")
        return content
