"""Minimal, reusable Groq client wrapper decoupled from ticket business logic."""

from collections.abc import Sequence
from dataclasses import dataclass
import logging
from typing import Any

from groq import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    Groq,
    GroqError,
    RateLimitError,
)

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)


class GroqConfigurationError(RuntimeError):
    """Raised when Groq is invoked without a configured GROQ_API_KEY."""


class GroqClientError(RuntimeError):
    """Raised when a Groq API call fails, times out, or returns invalid output."""


@dataclass(frozen=True)
class GroqCompletionResult:
    """Normalized chat completion response from Groq."""

    content: str
    model: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None


def _scrub_secret(text: str, secret: str | None) -> str:
    """Ensure secret values never leak into raised exception messages or logs."""
    if secret and secret in text:
        return text.replace(secret, "[REDACTED]")
    return text


class GroqService:
    """Thin, safe wrapper around the official Groq SDK."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
        timeout_seconds: float | None = None,
        settings: Settings | None = None,
        client: Any | None = None,
    ) -> None:
        cfg = settings or get_settings()
        if api_key is not None:
            resolved_key = api_key.strip() or None
        elif cfg.groq_api_key is not None:
            resolved_key = cfg.groq_api_key.get_secret_value().strip() or None
        else:
            resolved_key = None

        self._api_key = resolved_key
        self.model = (model or cfg.groq_model).strip()
        self.timeout_seconds = (
            timeout_seconds if timeout_seconds is not None else cfg.groq_timeout_seconds
        )
        self._client = client

    def __repr__(self) -> str:
        return (
            f"GroqService(configured={self.is_configured()}, "
            f"model={self.model!r}, timeout_seconds={self.timeout_seconds})"
        )

    def is_configured(self) -> bool:
        """Return True if a non-empty Groq API key is available."""
        return bool(self._api_key)

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        if not self._api_key:
            raise GroqConfigurationError(
                "Groq API key is not configured. Set GROQ_API_KEY in your local .env file."
            )
        self._client = Groq(
            api_key=self._api_key,
            timeout=self.timeout_seconds,
            max_retries=1,
        )
        return self._client

    def complete_chat(
        self,
        messages: Sequence[dict[str, str]],
        *,
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 1024,
    ) -> GroqCompletionResult:
        """Send a chat completion request using the official Groq SDK."""
        if not messages:
            raise ValueError("messages must contain at least one message.")

        target_model = (model or self.model).strip()
        client = self._get_client()

        try:
            response = client.chat.completions.create(
                model=target_model,
                messages=list(messages),
                temperature=temperature,
                max_tokens=max_tokens,
            )
        except APITimeoutError as exc:
            logger.warning("Groq request timed out (model=%s)", target_model)
            raise GroqClientError(
                f"Groq request timed out after {self.timeout_seconds}s."
            ) from exc
        except AuthenticationError as exc:
            logger.warning("Groq authentication failed (model=%s)", target_model)
            raise GroqClientError(
                "Groq authentication failed. Verify GROQ_API_KEY in your local .env file."
            ) from exc
        except RateLimitError as exc:
            logger.warning("Groq rate limit exceeded (model=%s)", target_model)
            raise GroqClientError("Groq rate limit exceeded. Please retry later.") from exc
        except APIConnectionError as exc:
            logger.warning("Groq connection error (model=%s)", target_model)
            raise GroqClientError("Unable to reach Groq API service.") from exc
        except APIStatusError as exc:
            logger.warning(
                "Groq API returned status %s (model=%s)", exc.status_code, target_model
            )
            raise GroqClientError(
                f"Groq API request failed with status {exc.status_code}."
            ) from exc
        except GroqError as exc:
            safe_detail = _scrub_secret(type(exc).__name__, self._api_key)
            logger.warning("Groq SDK error (%s, model=%s)", safe_detail, target_model)
            raise GroqClientError("Groq API request failed.") from exc

        choices = getattr(response, "choices", None) or []
        if not choices or not getattr(choices[0], "message", None):
            raise GroqClientError("Groq API returned an empty response.")

        content = choices[0].message.content or ""
        usage = getattr(response, "usage", None)
        return GroqCompletionResult(
            content=content,
            model=getattr(response, "model", target_model) or target_model,
            prompt_tokens=getattr(usage, "prompt_tokens", None) if usage else None,
            completion_tokens=getattr(usage, "completion_tokens", None) if usage else None,
        )


def get_groq_service() -> GroqService:
    """Create a GroqService reading current Settings (picks up .env edits cleanly)."""
    return GroqService(settings=Settings())
