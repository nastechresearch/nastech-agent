"""Behavior contracts for the shared DI fixtures (``nastech_home``, ``fake_llm``, ``fake_clock``)."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import pytest

from tests.fakes.fake_llm_provider import Error, Text


def test_nastech_home_writes_real_config_and_invalidates_readonly_cache(nastech_home):
    from nastech_cli.config import load_config_readonly

    nastech_home.write_config({"compression": {"enabled": False, "threshold": 0.42}})
    cfg = load_config_readonly()
    assert cfg["compression"]["enabled"] is False
    assert cfg["compression"]["threshold"] == 0.42

    nastech_home.write_config({"compression": {"threshold": 0.77}})
    assert load_config_readonly()["compression"]["threshold"] == 0.77


def test_fake_llm_serves_aux_queue_and_isolates_unhealthy_cache_across_tests(fake_llm):
    import openai
    from agent.auxiliary_client import call_llm

    fake_llm.push_aux(Error(503, "overloaded"), Text("recovered answer"))
    with pytest.raises(openai.InternalServerError):
        call_llm(task="compression", messages=[{"role": "user", "content": "first"}])

    resp = call_llm(task="compression", messages=[{"role": "user", "content": "second"}])
    assert resp.choices[0].message.content == "recovered answer"
    assert len(fake_llm.aux_requests()) == 2


def test_fake_llm_next_test_starts_clean_on_shared_module_server(fake_llm):
    from agent.auxiliary_client import call_llm

    assert fake_llm.requests == []
    fake_llm.push_aux(Text(None, reasoning="thinking only"))
    resp = call_llm(task="compression", messages=[{"role": "user", "content": "hi"}])
    assert resp.choices[0].message.content is None
    assert getattr(resp.choices[0].message, "reasoning_content", None) == "thinking only"


def test_fake_clock_freezes_nastech_time_and_keeps_asyncio_real(fake_clock, nastech_home):
    import cron.jobs as cron_jobs
    import nastech_time

    nastech_home.set_timezone("America/New_York", via_env=True)
    fake_clock.freeze(datetime(2026, 11, 1, 5, 30, tzinfo=UTC))
    # Bound imports (`from nastech_time import now as _nastech_now`) see the frozen wall clock.
    assert cron_jobs._nastech_now().isoformat() == "2026-11-01T01:30:00-04:00"

    fake_clock.advance(3600)
    assert nastech_time.now().isoformat() == "2026-11-01T01:30:00-05:00"

    fake_clock.install(cron_jobs)
    assert cron_jobs.time.monotonic() == 4600.0
    cron_jobs.time.sleep(10.0)
    assert fake_clock.sleep_calls == [10.0]
    assert cron_jobs.time.monotonic() == 4610.0

    # Global monotonic clock is untouched so asyncio timers keep running on real time.
    async def _check_loop_clock() -> float:
        await asyncio.sleep(0)
        return asyncio.get_running_loop().time()

    assert asyncio.run(_check_loop_clock()) != cron_jobs.time.monotonic()


def test_fake_clock_advance_moves_elapsed_seconds_across_zoneinfo_dst_fold(fake_clock, nastech_home):
    from zoneinfo import ZoneInfo
    import nastech_time

    ny = ZoneInfo("America/New_York")
    nastech_home.set_timezone("America/New_York", via_env=True)
    fake_clock.freeze(datetime(2026, 11, 1, 1, 30, tzinfo=ny, fold=0))
    assert nastech_time.now().isoformat() == "2026-11-01T01:30:00-04:00"

    fake_clock.advance(3600)
    assert nastech_time.now().isoformat() == "2026-11-01T01:30:00-05:00"
