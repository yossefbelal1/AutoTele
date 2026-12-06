# -*- coding: utf-8 -*-
"""
Comprehensive regression tests for:
1. Admin subscription renewal / Assil bug fix (stale 'expired' status + past-date validation + quick-extend + quick-gift + bulk-extend).
2. Preserving linked TelegramAccount string_session indefinitely across long expiry and auto-reviving on renewal.
3. Worker supervisor_loop auto-resume for stopped/inactive/paused/error accounts + safe error handling.
4. Admin troubleshooting endpoints (ping userbots count, resync-bots wake, actions/reboot, actions/emergency-stop).
5. Full Playwright interactive browser verification of Admin UI buttons, Edit Modal auto-status, Diagnostics healing buttons, Triage chips, and Ping result.
"""

from __future__ import annotations

import os
import sys
import pathlib
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import BackgroundTasks, HTTPException
from playwright.async_api import async_playwright
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.ext.compiler import compiles

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))


@compiles(JSONB, "sqlite")
def _compile_jsonb_sqlite(element, compiler, **kw):
    return "JSON"

from db_manager import ActiveAd, Base, TelegramAccount, User, WebCampaignTask  # noqa: E402
from main_api import (  # noqa: E402
    BulkExtendReq,
    ModifySubscriptionReq,
    QuickExtendReq,
    QuickGiftReq,
    admin_bulk_extend_subscriptions,
    admin_emergency_stop,
    admin_quick_gift,
    admin_troubleshoot_ping,
    admin_troubleshoot_resync_bots,
    get_user_health,
    modify_subscription,
    quick_extend_user_subscription,
    reboot_user_service,
)


async def _make_sqlite_session_factory():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    return engine, factory


class FakeRedis:
    def __init__(self):
        self.store = {}
        self.published = []

    async def get(self, key):
        return self.store.get(key)

    async def set(self, key, val, ex=None, nx=False):
        if nx and key in self.store:
            return False
        self.store[key] = val
        return True

    async def delete(self, *keys):
        removed = 0
        for k in keys:
            if k in self.store:
                del self.store[k]
                removed += 1
        return removed

    async def ttl(self, key):
        return 3600 if key in self.store else -2

    async def ping(self):
        return True

    async def publish(self, channel, message):
        self.published.append((channel, message))
        return 1


@pytest.mark.asyncio
async def test_assil_modify_subscription_auto_promotes_expired_to_active_and_revives_session():
    engine, session_factory = await _make_sqlite_session_factory()
    fake_redis = FakeRedis()
    admin = User(id=1, email="admin@telegauto.com", is_admin=True)
    past_dt = datetime(2026, 11, 21, 0, 0, 0, tzinfo=timezone.utc)
    future_str = "2099-12-20"

    async with session_factory() as sess:
        u = User(
            id=66,
            email="4g4grp1@gmail.com",
            full_name="Assil",
            password_hash="hash",
            subscription_plan="monthly",
            subscription_status="expired",
            subscription_end=past_dt,
            sub_alert_5d_sent=True,
            sub_alert_expired_sent=True,
            sub_shutdown_executed=True,
        )
        acc = TelegramAccount(
            id=29,
            user_id=66,
            phone="201010677786",
            api_id=12345,
            api_hash="hash",
            string_session="ASSIL_SAVED_SESSION_TOKEN",
            status="stopped",
            needs_reboot=False,
        )
        sess.add(u)
        sess.add(acc)
        await sess.commit()

    bg = BackgroundTasks()
    req = ModifySubscriptionReq(
        full_name="Assil",
        subscription_plan="biweekly",
        subscription_status="expired",  # Reproduces stale dropdown kept on 'expired'
        subscription_end=future_str,
        is_admin=False,
    )

    with (
        patch("main_api.AsyncSessionLocal", session_factory),
        patch("main_api.redis_client", fake_redis),
        patch("main_api.get_least_used_proxy", AsyncMock(return_value=None)),
    ):
        res = await modify_subscription(66, req, bg, admin_user=admin)

    assert res["status"] == "success"
    assert res["subscription_status"] == "active"

    async with session_factory() as sess:
        u_after = await sess.get(User, 66)
        acc_after = await sess.get(TelegramAccount, 29)
        assert u_after.subscription_status == "active"
        assert u_after.subscription_plan == "biweekly"
        assert u_after.subscription_end.year == 2099
        assert u_after.sub_shutdown_executed is False
        assert u_after.sub_alert_expired_sent is False
        assert acc_after.string_session == "ASSIL_SAVED_SESSION_TOKEN"
        assert acc_after.status == "active"
        assert acc_after.needs_reboot is True

    assert any('"tenant_id": 29' in m and '"wake_worker"' in m for _, m in fake_redis.published)
    await engine.dispose()


@pytest.mark.asyncio
async def test_modify_subscription_rejects_active_with_past_end_date_and_supports_explicit_expire():
    engine, session_factory = await _make_sqlite_session_factory()
    fake_redis = FakeRedis()
    admin = User(id=1, email="admin@telegauto.com", is_admin=True)

    async with session_factory() as sess:
        u = User(
            id=70,
            email="client70@example.com",
            password_hash="hash",
            subscription_plan="monthly",
            subscription_status="active",
            subscription_end=datetime.now(timezone.utc) + timedelta(days=20),
        )
        sess.add(u)
        await sess.commit()

    bg = BackgroundTasks()
    bad_req = ModifySubscriptionReq(
        subscription_plan="monthly",
        subscription_status="active",
        subscription_end="2020-01-01",
    )
    with (
        patch("main_api.AsyncSessionLocal", session_factory),
        patch("main_api.redis_client", fake_redis),
    ):
        with pytest.raises(HTTPException) as exc_info:
            await modify_subscription(70, bad_req, bg, admin_user=admin)
        assert exc_info.value.status_code == 400

        # Explicit expire of currently active user clamps end date <= now so DB never holds active future + expired status
        exp_req = ModifySubscriptionReq(
            subscription_plan="monthly",
            subscription_status="expired",
            subscription_end=(datetime.now(timezone.utc) + timedelta(days=20)).strftime("%Y-%m-%d"),
        )
        res = await modify_subscription(70, exp_req, bg, admin_user=admin)
        assert res["subscription_status"] == "expired"

    async with session_factory() as sess:
        u_after = await sess.get(User, 70)
        end_dt = u_after.subscription_end
        if end_dt.tzinfo is None:
            end_dt = end_dt.replace(tzinfo=timezone.utc)
        assert u_after.subscription_status == "expired"
        assert end_dt <= datetime.now(timezone.utc) + timedelta(seconds=1)

    await engine.dispose()


@pytest.mark.asyncio
async def test_quick_gift_quick_extend_bulk_extend_and_resync_preserve_and_revive_long_expired_accounts():
    engine, session_factory = await _make_sqlite_session_factory()
    fake_redis = FakeRedis()
    admin = User(id=1, email="admin@telegauto.com", is_admin=True)
    long_past = datetime.now(timezone.utc) - timedelta(days=180)

    async with session_factory() as sess:
        u1 = User(
            id=101,
            email="long_expired_1@example.com",
            password_hash="hash",
            subscription_plan="monthly",
            subscription_status="expired",
            subscription_end=long_past,
            sub_shutdown_executed=True,
            sub_alert_expired_sent=True,
        )
        acc1 = TelegramAccount(
            id=201,
            user_id=101,
            phone="201111111111",
            api_id=123,
            api_hash="h",
            string_session="LONG_PRESERVED_SESSION_1",
            status="stopped",
            needs_reboot=False,
        )
        u2 = User(
            id=102,
            email="long_expired_2@example.com",
            password_hash="hash",
            subscription_plan="trial",
            subscription_status="expired",
            subscription_end=long_past,
            sub_shutdown_executed=True,
        )
        acc2 = TelegramAccount(
            id=202,
            user_id=102,
            phone="201222222222",
            api_id=123,
            api_hash="h",
            string_session="LONG_PRESERVED_SESSION_2",
            status="banned",  # e.g. stale auth flag from months ago
            needs_reboot=False,
        )
        sess.add_all([u1, acc1, u2, acc2])
        await sess.commit()

    bg = BackgroundTasks()
    with (
        patch("main_api.AsyncSessionLocal", session_factory),
        patch("main_api.redis_client", fake_redis),
        patch("cache_manager.redis_client", fake_redis),
        patch("main_api.get_least_used_proxy", AsyncMock(return_value=None)),
    ):
        # 1. Expired user health MUST reassure session is preserved and point to billing, NEVER /app/engines/connect
        health_exp = await get_user_health(user_id=101)
        assert health_exp["components"]["telegram_account"]["action_url"] == "/app/billing"
        assert "محفوظ" in health_exp["components"]["telegram_account"]["title"]

        # 2. quick-extend revives account 201 immediately without touching string_session
        qe_res = await quick_extend_user_subscription(101, QuickExtendReq(plan="biweekly"), bg, admin_user=admin)
        assert qe_res["subscription_status"] == "active"

        # 3. quick-gift revives account 202 and resets alert flags
        qg_res = await admin_quick_gift(102, QuickGiftReq(gift_type="days_3"), bg, admin_user=admin)
        assert qg_res["subscription_status"] == "active"

        # 4. Active user health while engine is rebooting shows 'recovering', NOT re-link
        health_rec = await get_user_health(user_id=101)
        assert health_rec["components"]["telegram_account"]["status"] == "recovering"
        assert health_rec["components"]["telegram_account"]["action_url"] != "/app/engines/connect"

        # 5. Simulate stopped state on an active user, test resync-bots + ping userbots stats
        async with session_factory() as sess:
            acc1_db = await sess.get(TelegramAccount, 201)
            acc1_db.status = "stopped"
            await sess.commit()

        resync_res = await admin_troubleshoot_resync_bots(admin_user=admin)
        assert resync_res["resynced"] >= 1

        ping_res = await admin_troubleshoot_ping(admin_user=admin)
        assert ping_res["userbots"]["active"] == 2
        assert ping_res["userbots"]["total"] == 2

        # 6. Bulk extend + reboot + emergency stop routes
        bulk_res = await admin_bulk_extend_subscriptions(BulkExtendReq(days=5), admin_user=admin)
        assert bulk_res["extended_count"] == 2

        reb_res = await reboot_user_service(101, admin_user=admin)
        assert reb_res["status"] == "success"

        stop_res = await admin_emergency_stop(101, admin_user=admin)
        assert stop_res["status"] == "success"

    async with session_factory() as sess:
        assert (await sess.get(TelegramAccount, 201)).string_session == "LONG_PRESERVED_SESSION_1"
        assert (await sess.get(TelegramAccount, 202)).string_session == "LONG_PRESERVED_SESSION_2"
        assert (await sess.get(User, 102)).sub_shutdown_executed is False

    await engine.dispose()


def test_worker_supervisor_includes_stopped_and_inactive_and_protects_sessions():
    worker_src = (REPO_ROOT / "worker.py").read_text(encoding="utf-8")
    assert '"stopped", "inactive"' in worker_src
    assert 'command in ("wake_worker", "reboot_worker")' in worker_src
    assert "Never mark an expired user's preserved session as permanently banned" in worker_src


@pytest.mark.asyncio
async def test_admin_renewal_and_all_buttons_playwright():
    admin_html = (REPO_ROOT / "frontend" / "admin.html").resolve()
    admin_js = (REPO_ROOT / "frontend" / "admin.js").resolve()
    assert admin_html.exists() and admin_js.exists()

    import json as _json

    mock_users = [
        {
            "id": 66,
            "email": "4g4grp1@gmail.com",
            "full_name": "Assil",
            "phones": ["201010677786"],
            "telegram_accounts": [{"id": 29, "phone": "201010677786", "status": "stopped", "needs_reboot": False}],
            "telegram_accounts_count": 1,
            "active_engines_count": 0,
            "banned_engines_count": 0,
            "paused_engines_count": 1,
            "error_engines_count": 0,
            "operational_status": "paused",
            "operational_label": "متوقف مؤقتاً",
            "is_sub_expired": True,
            "is_admin": False,
            "is_pending_approval": False,
            "is_archived": False,
            "subscription_plan": "monthly",
            "subscription_status": "expired",
            "subscription_end": "2026-11-21 00:00:00",
            "remaining_days": 0,
            "credits": 100,
        },
        {
            "id": 79,
            "email": "unlinked@test.com",
            "full_name": "Unlinked User",
            "phones": [],
            "telegram_accounts": [],
            "telegram_accounts_count": 0,
            "active_engines_count": 0,
            "banned_engines_count": 0,
            "paused_engines_count": 0,
            "error_engines_count": 0,
            "operational_status": "unlinked",
            "operational_label": "غير مربوط",
            "is_sub_expired": False,
            "is_admin": False,
            "is_pending_approval": False,
            "is_archived": False,
            "subscription_plan": "trial",
            "subscription_status": "active",
            "subscription_end": "2099-12-30 00:00:00",
            "remaining_days": 30,
            "credits": 500,
        },
    ]

    recorded_api_calls = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(viewport={"width": 1366, "height": 900})
        await context.add_init_script("localStorage.setItem('admin_token', 'test_admin_token'); window.confirm = () => true;")
        page = await context.new_page()

        js_errors = []
        page.on("pageerror", lambda err: js_errors.append(str(err)))

        async def handle_route(route):
            req = route.request
            url = req.url
            from urllib.parse import urlparse
            path = urlparse(url).path

            if path == "/admin" or (path == "/admin/users" and req.headers.get("accept", "").startswith("text/html")):
                await route.fulfill(status=200, content_type="text/html; charset=utf-8", body=admin_html.read_text(encoding="utf-8"))
                return
            api_path = path[4:] if path.startswith("/api/") else path
            if api_path in ("/admin.js", "/style.css", "/admin-dashboard.css", "/manifest.json") or api_path.startswith("/static/"):
                rel = api_path[len("/static/"):] if api_path.startswith("/static/") else api_path.lstrip("/")
                fpath = (REPO_ROOT / "frontend" / rel).resolve()
                if fpath.exists() and str(fpath).startswith(str((REPO_ROOT / "frontend").resolve())):
                    ctype = "application/javascript; charset=utf-8" if rel.endswith(".js") else ("text/css; charset=utf-8" if rel.endswith(".css") else ("application/json" if rel.endswith(".json") else "text/plain"))
                    await route.fulfill(status=200, content_type=ctype, body=fpath.read_bytes())
                    return
                await route.fulfill(status=200, content_type="text/plain", body="")
                return
            if api_path.startswith("/admin/"):
                body_data = None
                if req.post_data:
                    try:
                        body_data = _json.loads(req.post_data)
                    except Exception:
                        body_data = req.post_data
                recorded_api_calls.append({"endpoint": api_path, "method": req.method, "body": body_data})
                path = api_path

                if path == "/admin/users":
                    await route.fulfill(status=200, content_type="application/json", body=_json.dumps(mock_users))
                    return
                if path in ("/admin/stats", "/admin/system-stats"):
                    payload = {"total_users": 2, "active_users": 1, "pending_payments": 0, "active_campaigns": 0, "total_revenue": 0, "db_healthy": True, "redis_healthy": True, "userbots": {"active": 3, "paused": 1, "stopped": 1, "error": 0}, "cpu_percent": 10, "memory_percent": 25, "memory_used_mb": 512, "memory_total_mb": 2048, "uptime_formatted": "1h"}
                    await route.fulfill(status=200, content_type="application/json", body=_json.dumps(payload))
                    return
                if path == "/admin/troubleshoot/ping":
                    payload = {"status": "success", "overall_healthy": True, "db": {"healthy": True, "latency_ms": 1.5}, "redis": {"healthy": True, "latency_ms": 0.8}, "userbots": {"active": 3, "paused": 1, "stopped": 1, "error": 0, "total": 5}}
                    await route.fulfill(status=200, content_type="application/json", body=_json.dumps(payload))
                    return
                if path == "/admin/users/66/diagnostics":
                    payload = {
                        "status": "success",
                        "user": {**mock_users[0], "ip_addresses": ["1.2.3.4"], "user_agents": ["Chrome"]},
                        "stats": {"engines_count": 1, "active_ads_count": 0, "stuck_ads_count": 2, "templates_count": 1, "failed_tasks_count": 1, "pending_tasks_count": 0, "total_published_count": 10, "total_cached_channels": 0},
                        "engines": [{"id": 29, "phone": "201010677786", "status": "banned", "proxy": "direct", "needs_reboot": False}],
                        "detected_issues": [
                            {"severity": "danger", "code": "EXPIRED_SUB", "title": "منتهي", "desc": "منتهي", "fix_action": "gift_days", "action_label": "تمديد"},
                            {"severity": "warning", "code": "UNLINKED", "title": "غير مربوط", "desc": "غير مربوط", "fix_action": "impersonate", "action_label": "دخول"},
                            {"severity": "danger", "code": "BANNED", "title": "جلسة", "desc": "جلسة", "fix_action": "reboot", "action_label": "إعادة"},
                            {"severity": "warning", "code": "STUCK", "title": "عالقة", "desc": "عالقة", "fix_action": "purge_stuck_ads", "action_label": "تنظيف"},
                            {"severity": "warning", "code": "RATE", "title": "حدود", "desc": "حدود", "fix_action": "reset_limits", "action_label": "فك"},
                            {"severity": "info", "code": "CHANS", "title": "قنوات", "desc": "قنوات", "fix_action": "resync_channels", "action_label": "مزامنة"},
                            {"severity": "warning", "code": "FAIL", "title": "فاشلة", "desc": "فاشلة", "fix_action": "emergency_stop", "action_label": "إيقاف"},
                        ],
                    }
                    await route.fulfill(status=200, content_type="application/json", body=_json.dumps(payload))
                    return
                if path in ("/admin/payments", "/admin/active-campaigns", "/admin/broadcast-campaigns", "/admin/subscriptions/lifecycle"):
                    body = {"users": []} if path == "/admin/subscriptions/lifecycle" else []
                    await route.fulfill(status=200, content_type="application/json", body=_json.dumps(body))
                    return
                await route.fulfill(status=200, content_type="application/json", body=_json.dumps({"status": "success", "message": "ok", "cleared_keys": 5, "resynced": 1, "extended_count": 1}))
                return
            await route.abort()

        await page.route("http://127.0.0.1/**", handle_route)
        await page.route("https://fonts.googleapis.com/**", lambda r: r.abort())
        await page.route("https://fonts.gstatic.com/**", lambda r: r.abort())
        await page.route("https://cdn.jsdelivr.net/**", lambda r: r.abort())
        await page.goto("http://127.0.0.1/admin", wait_until="domcontentloaded")
        await page.wait_for_selector('.nav-tab[data-route="/admin/users"]')
        await page.locator('.nav-tab[data-route="/admin/users"]').click()
        await page.wait_for_selector("#admin-users-cards-grid .adm-user-block-card")

        # 1. Verify unlinked triage chip rendered and works
        assert await page.locator("#triage-count-unlinked").inner_text() == "1"
        await page.locator('[data-filter="unlinked"]').click()
        assert await page.locator("#admin-users-cards-grid .adm-user-block-card").count() == 1
        await page.locator('[data-filter="all"]').click()

        # 2. Reproduce Assil Edit Modal workflow
        await page.evaluate("openAdminEditModal(66)")
        await page.wait_for_selector("#admin-edit-modal:not(.hidden)")

        status_options = await page.locator("#edit-user-status option").all_inner_texts()
        assert len(status_options) >= 4
        assert await page.locator("#edit-user-status").input_value() == "expired"

        # Changing end date to future auto-switches status to 'active'
        await page.locator("#edit-user-end-date").fill("2099-12-25")
        await page.locator("#edit-user-end-date").dispatch_event("change")
        assert await page.locator("#edit-user-status").input_value() == "active"

        # Even if user leaves dropdown on 'expired' while setting a future date, save auto-promotes it
        await page.locator("#edit-user-status").select_option("expired")
        await page.locator("#btn-save-admin-edit").click()
        await page.wait_for_timeout(150)

        save_calls = [c for c in recorded_api_calls if c["endpoint"] == "/admin/users/66/modify-subscription"]
        assert len(save_calls) == 1
        assert save_calls[0]["body"]["subscription_status"] == "active"
        assert save_calls[0]["body"]["subscription_end"] == "2099-12-25"

        # 3. Verify 1-click direct renewal button inside edit modal
        await page.evaluate("openAdminEditModal(66)")
        await page.locator("#btn-direct-renew-biweekly").click()
        await page.wait_for_timeout(150)
        qe_calls = [c for c in recorded_api_calls if c["endpoint"] == "/admin/users/66/quick-extend"]
        assert len(qe_calls) == 1
        assert qe_calls[0]["body"]["plan"] == "biweekly"

        # 4. Verify ALL 7 diagnostics healing buttons render and reboot/emergency_stop trigger real calls
        await page.evaluate("openUserDiagnosticsModal(66)")
        await page.wait_for_selector("#modal-client-diagnostics:not(.hidden)")
        await page.wait_for_selector("#diag-problems-container .btn-problem-solve")
        assert await page.locator("#diag-problems-container .btn-problem-solve").count() == 7

        await page.evaluate("triggerHealingAction('reboot')")
        await page.evaluate("triggerHealingAction('emergency-stop')")
        await page.wait_for_timeout(150)
        diag_endpoints = [c["endpoint"] for c in recorded_api_calls]
        assert "/admin/users/66/actions/reboot" in diag_endpoints
        assert "/admin/users/66/actions/emergency-stop" in diag_endpoints

        # 5. Verify Troubleshooting Ping updates #ping-result-bots
        await page.evaluate("document.getElementById('modal-client-diagnostics').classList.add('hidden')")
        await page.locator('.nav-tab[data-route="/admin/health"]').click()
        await page.locator("#btn-troubleshoot-ping").click()
        await page.wait_for_timeout(150)
        bots_text = await page.locator("#ping-result-bots").inner_text()
        assert "3" in bots_text and "5" in bots_text

        assert js_errors == [], f"Unexpected JS errors: {js_errors}"
        await browser.close()
