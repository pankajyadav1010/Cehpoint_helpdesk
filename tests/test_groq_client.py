import logging
from types import SimpleNamespace
from groq import APIConnectionError, APIStatusError, APITimeoutError, AuthenticationError, Groq
import httpx
import pytest

from app.config import Settings
from app.services.groq_client import (
    GroqClientError,
    GroqConfigurationError,
    GroqService,
)


def test_app_starts_normally_without_groq_api_key(client, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    settings = Settings(_env_file=None)
    assert settings.groq_api_key is None
    assert settings.has_groq_api_key is False

    resp = client.get("/submit")
    assert resp.status_code == 200


def test_settings_loads_groq_config_and_masks_secret(monkeypatch):
    dummy_secret = "gsk_dummy_secret_not_real_98765"
    monkeypatch.setenv("GROQ_API_KEY", dummy_secret)
    monkeypatch.setenv("GROQ_MODEL", "openai/gpt-oss-120b")
    monkeypatch.setenv("GROQ_TIMEOUT_SECONDS", "9.5")

    settings = Settings(_env_file=None)
    assert settings.has_groq_api_key is True
    assert settings.groq_model == "openai/gpt-oss-120b"
    assert settings.groq_timeout_seconds == 9.5
    assert dummy_secret not in repr(settings)
    assert dummy_secret not in str(settings)

    # Empty string placeholder behaves identically to unset key
    monkeypatch.setenv("GROQ_API_KEY", "   ")
    empty_settings = Settings(_env_file=None)
    assert empty_settings.groq_api_key is None
    assert empty_settings.has_groq_api_key is False


def test_settings_and_groq_service_load_from_dotenv_file(tmp_path):
    dotenv_file = tmp_path / ".env"
    dummy_secret = "gsk_dummy_dotenv_test_not_real_24680"
    dotenv_file.write_text(
        f"GROQ_API_KEY={dummy_secret}\nGROQ_MODEL=openai/gpt-oss-120b\n",
        encoding="utf-8",
    )

    loaded = Settings(_env_file=dotenv_file)
    assert loaded.has_groq_api_key is True
    assert loaded.groq_model == "openai/gpt-oss-120b"
    assert dummy_secret not in repr(loaded)

    svc = GroqService(settings=loaded)
    assert svc.is_configured() is True
    assert svc.model == "openai/gpt-oss-120b"
    assert dummy_secret not in repr(svc)


def test_groq_service_unconfigured_raises_safe_error():
    service = GroqService(settings=Settings(_env_file=None, groq_api_key=None))
    assert service.is_configured() is False
    with pytest.raises(GroqConfigurationError):
        service.complete_chat([{"role": "user", "content": "Hello"}])


def test_groq_service_initializes_official_sdk_and_masks_repr():
    dummy_secret = "gsk_dummy_secret_not_real_12345"
    settings = Settings(
        _env_file=None,
        groq_api_key=dummy_secret,
        groq_model="openai/gpt-oss-20b",
        groq_timeout_seconds=12.0,
    )
    service = GroqService(settings=settings)
    assert service.is_configured() is True
    assert dummy_secret not in repr(service)

    sdk_client = service._get_client()
    assert isinstance(sdk_client, Groq)
    assert sdk_client.timeout == 12.0


def test_groq_service_complete_chat_success():
    fake_response = SimpleNamespace(
        model="openai/gpt-oss-20b",
        choices=[SimpleNamespace(message=SimpleNamespace(content="Hello from Groq"))],
        usage=SimpleNamespace(prompt_tokens=12, completion_tokens=4),
    )

    class _FakeCompletions:
        def create(self, **kwargs):
            assert kwargs["model"] == "openai/gpt-oss-20b"
            return fake_response

    fake_client = SimpleNamespace(chat=SimpleNamespace(completions=_FakeCompletions()))
    service = GroqService(
        api_key="gsk_dummy_secret_not_real_12345",
        model="openai/gpt-oss-20b",
        client=fake_client,
    )

    result = service.complete_chat([{"role": "user", "content": "Hi"}])
    assert result.content == "Hello from Groq"
    assert result.model == "openai/gpt-oss-20b"
    assert result.prompt_tokens == 12
    assert result.completion_tokens == 4


def test_groq_service_handles_errors_safely_without_logging_secret(caplog):
    dummy_secret = "gsk_dummy_secret_not_real_55555"
    req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")

    class _TimeoutCompletions:
        def create(self, **_kwargs):
            raise APITimeoutError(request=req)

    class _AuthCompletions:
        def create(self, **_kwargs):
            resp = httpx.Response(401, request=req)
            raise AuthenticationError(
                message=f"Invalid key {dummy_secret}",
                response=resp,
                body=None,
            )

    class _ConnCompletions:
        def create(self, **_kwargs):
            raise APIConnectionError(request=req)

    class _StatusCompletions:
        def create(self, **_kwargs):
            resp = httpx.Response(503, request=req)
            raise APIStatusError(message="Service unavailable", response=resp, body=None)

    caplog.set_level(logging.DEBUG)

    for completions, expected_text in (
        (_TimeoutCompletions(), "timed out"),
        (_AuthCompletions(), "authentication failed"),
        (_ConnCompletions(), "unable to reach"),
        (_StatusCompletions(), "status 503"),
    ):
        fake_client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
        service = GroqService(
            api_key=dummy_secret,
            model="openai/gpt-oss-20b",
            timeout_seconds=5.0,
            client=fake_client,
        )
        with pytest.raises(GroqClientError) as exc_info:
            service.complete_chat([{"role": "user", "content": "Ping"}])
        assert expected_text in str(exc_info.value).lower()
        assert dummy_secret not in str(exc_info.value)

    for record in caplog.records:
        assert dummy_secret not in record.getMessage()
