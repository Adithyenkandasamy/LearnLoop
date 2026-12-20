"""Integration configuration tests: Settings loading, LLM provider, URL normalization, errors."""

from pathlib import Path

import pytest
import redis
from app.core.config import Settings, normalize_database_url
from app.core.db import create_db_engine
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import OperationalError


def test_normalize_database_url_variants() -> None:
    assert (
        normalize_database_url("postgres://user:pass@localhost:5432/db")
        == "postgresql+psycopg://user:pass@localhost:5432/db"
    )
    assert (
        normalize_database_url("postgresql://user:pass@localhost:5432/db")
        == "postgresql+psycopg://user:pass@localhost:5432/db"
    )
    assert (
        normalize_database_url("postgresql+psycopg://user:pass@localhost:5432/db")
        == "postgresql+psycopg://user:pass@localhost:5432/db"
    )
    assert normalize_database_url("sqlite:///./local.db") == "sqlite:///./local.db"


def test_settings_env_file_precedence_and_process_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root_env = tmp_path / "root.env"
    backend_env = tmp_path / "backend.env"
    root_env.write_text(
        "APP_NAME=RootApp\n"
        "FRONTEND_ORIGIN=http://root.example\n"
        "GEMINI_API_KEY=\n"
        "ANTHROPIC_API_KEY=\n"
        "YOUTUBE_API_KEY=   \n"
        "DATABASE_URL=postgres://root:pw@localhost:5432/rootdb\n",
        encoding="utf-8",
    )
    backend_env.write_text(
        "APP_NAME=BackendApp\n"
        "ENABLE_UNOFFICIAL_TRANSCRIPTS=true\n",
        encoding="utf-8",
    )

    for var in (
        "APP_NAME",
        "LLM_PROVIDER",
        "GEMINI_API_KEY",
        "ANTHROPIC_API_KEY",
        "YOUTUBE_API_KEY",
        "DATABASE_URL",
    ):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("FRONTEND_ORIGIN", "http://env.example")

    cfg = Settings(_env_file=(root_env, backend_env))  # type: ignore[call-arg]
    assert cfg.app_name == "BackendApp"
    assert cfg.frontend_origin == "http://env.example"
    assert cfg.enable_unofficial_transcripts is True
    assert cfg.llm_provider == "gemini"
    assert cfg.gemini_api_key is None
    assert cfg.anthropic_api_key is None
    assert cfg.youtube_api_key is None
    assert cfg.database_url == "postgresql+psycopg://root:pw@localhost:5432/rootdb"
    assert cfg.is_sqlite is False


def test_settings_defaults_without_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in (
        "LLM_PROVIDER",
        "GEMINI_API_KEY",
        "GEMINI_MODEL",
        "ANTHROPIC_API_KEY",
        "ANTHROPIC_MODEL",
        "YOUTUBE_API_KEY",
        "ENABLE_UNOFFICIAL_TRANSCRIPTS",
        "DATABASE_URL",
        "REDIS_URL",
    ):
        monkeypatch.delenv(var, raising=False)

    cfg = Settings(_env_file=None)  # type: ignore[call-arg]
    assert cfg.llm_provider == "gemini"
    assert cfg.gemini_api_key is None
    assert cfg.gemini_model == "gemini-3.5-flash-lite"
    assert cfg.anthropic_api_key is None
    assert cfg.anthropic_model == "claude-sonnet-4-6"
    assert cfg.active_llm_api_key is None
    assert cfg.active_llm_model == "gemini-3.5-flash-lite"
    assert cfg.youtube_api_key is None
    assert cfg.enable_unofficial_transcripts is False
    assert cfg.database_url.startswith("postgresql+psycopg://")
    assert cfg.redis_url.startswith("redis://")


def test_llm_provider_switching_and_validation() -> None:
    gemini_cfg = Settings(
        _env_file=None,  # type: ignore[call-arg]
        llm_provider="  GEMINI ",
        gemini_api_key=" test-gemini-placeholder ",
        anthropic_api_key="test-claude-placeholder",
    )
    assert gemini_cfg.llm_provider == "gemini"
    assert gemini_cfg.active_llm_api_key == "test-gemini-placeholder"
    assert gemini_cfg.active_llm_model == "gemini-3.5-flash-lite"

    claude_cfg = Settings(
        _env_file=None,  # type: ignore[call-arg]
        llm_provider="CLAUDE",
        gemini_api_key="test-gemini-placeholder",
        anthropic_api_key=" test-claude-placeholder ",
        anthropic_model="claude-sonnet-4-6",
    )
    assert claude_cfg.llm_provider == "claude"
    assert claude_cfg.active_llm_api_key == "test-claude-placeholder"
    assert claude_cfg.active_llm_model == "claude-sonnet-4-6"

    empty_keys_cfg = Settings(
        _env_file=None,  # type: ignore[call-arg]
        gemini_api_key="   ",
        anthropic_api_key="",
        youtube_api_key="\t\n",
    )
    assert empty_keys_cfg.gemini_api_key is None
    assert empty_keys_cfg.anthropic_api_key is None
    assert empty_keys_cfg.youtube_api_key is None

    with pytest.raises(ValidationError):
        Settings(_env_file=None, llm_provider="openai")  # type: ignore[call-arg,arg-type]


def test_settings_env_file_config_targets_repo_root_and_backend() -> None:
    env_files = Settings.model_config.get("env_file")
    assert isinstance(env_files, tuple)
    resolved = [Path(p).resolve() for p in env_files]
    assert len(resolved) == 2
    # Root .env first, backend/.env second so backend/.env overrides repo root .env.
    assert resolved[0].name == ".env"
    assert resolved[1].name == ".env"
    assert resolved[1].parent.name == "backend"
    assert resolved[0].parent == resolved[1].parent.parent


def test_create_db_engine_normalizes_postgres_url_and_fails_cleanly() -> None:
    engine = create_db_engine("postgres://learnloop:learnloop@127.0.0.1:1/nonexistent")
    try:
        assert engine.dialect.name == "postgresql"
        assert engine.dialect.driver == "psycopg"
        with pytest.raises(OperationalError), engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    finally:
        engine.dispose()


def test_unreachable_redis_raises_connection_error() -> None:
    client = redis.Redis.from_url(
        "redis://127.0.0.1:1/0",
        socket_connect_timeout=0.5,
        socket_timeout=0.5,
    )
    try:
        with pytest.raises((redis.ConnectionError, redis.TimeoutError)):
            client.ping()
    finally:
        client.close()
