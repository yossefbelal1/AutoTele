# -*- coding: utf-8 -*-
"""Regression tests for worker startup DB initialization and disabled status bot handling."""

from __future__ import annotations

import asyncio
import logging
import pathlib
import sys
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import status_bot
import worker


@pytest.mark.asyncio
async def test_start_global_engine_awaits_init_db_before_background_tasks(monkeypatch):
    call_order: list[str] = []

    async def fake_init_db():
        call_order.append("init_db")

    async def fake_load_jobs():
        call_order.append("load_scheduled_jobs_from_redis")

    def _make_worker_stub(name: str):
        async def _stub():
            call_order.append(name)
        return _stub

    monkeypatch.setattr(worker, "init_db", fake_init_db)
    monkeypatch.setattr(worker, "_run_status_bot_safely", _make_worker_stub("_run_status_bot_safely"))
    monkeypatch.setattr(worker, "load_scheduled_jobs_from_redis", fake_load_jobs)
    monkeypatch.setattr(worker, "supervisor_loop", _make_worker_stub("supervisor_loop"))
    monkeypatch.setattr(worker, "global_cleaner_worker", _make_worker_stub("global_cleaner_worker"))
    monkeypatch.setattr(worker, "periodic_memory_optimizer", _make_worker_stub("periodic_memory_optimizer"))
    monkeypatch.setattr(worker, "poll_web_campaign_tasks", _make_worker_stub("poll_web_campaign_tasks"))
    monkeypatch.setattr(worker, "redis_pubsub_listener", _make_worker_stub("redis_pubsub_listener"))
    monkeypatch.setattr(worker, "subscription_lifecycle_worker", _make_worker_stub("subscription_lifecycle_worker"))
    monkeypatch.setattr(worker, "dialog_filters_sync_worker", _make_worker_stub("dialog_filters_sync_worker"))
    monkeypatch.setattr(worker, "daily_status_bot_health_worker", _make_worker_stub("daily_status_bot_health_worker"))

    await worker.start_global_engine()

    assert call_order[0] == "init_db"
    assert "load_scheduled_jobs_from_redis" in call_order
    assert "supervisor_loop" in call_order
    assert "poll_web_campaign_tasks" in call_order
    assert call_order.index("init_db") < call_order.index("load_scheduled_jobs_from_redis")
    assert call_order.index("init_db") < call_order.index("supervisor_loop")
    assert call_order.index("init_db") < call_order.index("poll_web_campaign_tasks")


@pytest.mark.asyncio
async def test_init_db_with_retry_recovers_after_transient_error(monkeypatch):
    attempts = {"count": 0}

    async def flaky_init_db():
        attempts["count"] += 1
        if attempts["count"] < 2:
            raise RuntimeError("Postgres warming up")

    sleep_mock = AsyncMock()
    monkeypatch.setattr(worker, "init_db", flaky_init_db)
    monkeypatch.setattr(worker.asyncio, "sleep", sleep_mock)

    await worker._init_db_with_retry(max_attempts=3, retry_delay=0.01)

    assert attempts["count"] == 2
    sleep_mock.assert_awaited_once()


@pytest.mark.asyncio
async def test_run_status_bot_safely_catches_exceptions(caplog):
    with patch("status_bot.start_status_bot", new_callable=AsyncMock, side_effect=RuntimeError("boom")):
        with caplog.at_level(logging.ERROR):
            task = asyncio.create_task(worker._run_status_bot_safely())
            await task
            assert task.exception() is None

    assert any("Error starting status bot" in rec.message for rec in caplog.records)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "env_vars",
    [
        {"STATUS_BOT_TOKEN": "staging_disabled_placeholder"},
        {"STATUS_BOT_TOKEN": "staging_disabled_anything"},
        {"STATUS_BOT_TOKEN": "disabled"},
        {"STATUS_BOT_TOKEN": "placeholder"},
        {"STATUS_BOT_TOKEN": "none"},
        {"STATUS_BOT_TOKEN": ""},
        {"STATUS_BOT_ENABLED": "false", "STATUS_BOT_TOKEN": "123456:real-looking-token"},
        {"STATUS_BOT_ENABLED": "0", "STATUS_BOT_TOKEN": "123456:real-looking-token"},
        {"STATUS_BOT_ENABLED": "no", "STATUS_BOT_TOKEN": "123456:real-looking-token"},
        {"STATUS_BOT_ENABLED": "off", "STATUS_BOT_TOKEN": "123456:real-looking-token"},
    ],
)
async def test_start_status_bot_disabled_returns_cleanly_without_db_queries(monkeypatch, caplog, env_vars):
    monkeypatch.delenv("STATUS_BOT_ENABLED", raising=False)
    monkeypatch.delenv("STATUS_BOT_TOKEN", raising=False)
    monkeypatch.delenv("STATUS_BOT_API_ID", raising=False)
    monkeypatch.delenv("STATUS_BOT_API_HASH", raising=False)
    for k, v in env_vars.items():
        monkeypatch.setenv(k, v)

    session_mock = MagicMock()
    client_mock = MagicMock()
    monkeypatch.setattr(status_bot, "AsyncSessionLocal", session_mock)
    monkeypatch.setattr(status_bot, "Client", client_mock)

    with caplog.at_level(logging.INFO):
        await status_bot.start_status_bot()

    session_mock.assert_not_called()
    client_mock.assert_not_called()
    assert any(
        rec.levelno == logging.INFO and "Status bot will not start" in rec.message
        for rec in caplog.records
    )
