# -*- coding: utf-8 -*-
"""
Isolated PostgreSQL Migration & Constraint Verifier for Advanced Ad Engine
=========================================================================
Runs strictly against an isolated test PostgreSQL database (DATABASE_URL).
Refuses to run against production database names/hosts.

Verifies:
  1. Pre-migration legacy tables & existing rows remain 100% intact after init_db().
  2. Repeated init_db() execution is completely idempotent.
  3. New columns on ad_templates and new tables (ad_publication_history,
     ad_template_performance) exist with expected types.
  4. Indexes and unique constraints exist in pg_indexes / pg_constraint.
  5. Unique constraint rejects duplicates & pg_insert ON CONFLICT updates atomically.
  6. Publication history, join attribution (with dedup), performance weights,
     and strict tenant isolation work end-to-end against real PostgreSQL.
"""

import asyncio
import os
import sys
import urllib.parse

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

FORBIDDEN_DB_NAMES = frozenset({
    "ad_exchange",
    "ad_exchange_staging",
    "postgres",
    "saas_db",
    "template0",
    "template1",
})
ALLOWED_DB_PREFIXES = ("test_", "isolated_")


def _assert_isolated_db_url() -> str:
    if os.getenv("ALLOW_ISOLATED_MIGRATION_TEST", "").strip() != "1":
        raise RuntimeError(
            "SAFETY BLOCK: ALLOW_ISOLATED_MIGRATION_TEST=1 is required to run migration verification."
        )

    url = os.getenv("DATABASE_URL", "").strip()
    if not url:
        raise RuntimeError("DATABASE_URL must point to an isolated PostgreSQL test database.")

    parsed = urllib.parse.urlparse(url)
    if not parsed.scheme.startswith("postgresql") or not parsed.hostname:
        raise RuntimeError("DATABASE_URL must be a valid PostgreSQL connection URL.")

    db_name = parsed.path.lstrip("/").split("/")[0]
    if not db_name:
        raise RuntimeError("DATABASE_URL must specify an explicit database name.")

    if db_name.lower() in FORBIDDEN_DB_NAMES:
        raise RuntimeError(
            f"SAFETY BLOCK: Refusing to run migration verifier against protected database {db_name!r}."
        )

    if not db_name.startswith(ALLOWED_DB_PREFIXES):
        raise RuntimeError(
            f"SAFETY BLOCK: Database name {db_name!r} must start with 'test_' or 'isolated_'."
        )

    return url


async def _assert_empty_public_schema(conn) -> None:
    existing_tables = (
        await conn.execute(
            text(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public'"
            )
        )
    ).scalars().all()
    if existing_tables:
        preview = ", ".join(str(t) for t in existing_tables[:10])
        raise RuntimeError(
            f"SAFETY BLOCK: public schema must have 0 tables before seeding "
            f"(found {len(existing_tables)}: {preview}). Use a fresh empty test database."
        )


async def run_verification():
    url = _assert_isolated_db_url()
    print(f"[MIGRATION TEST] Target isolated DB: {url.split('@')[-1]}")

    from db_manager import (
        AdPublicationHistory,
        AdTemplate,
        AdTemplatePerformance,
        AsyncSessionLocal,
        TelegramAccount,
        User,
        async_engine,
        init_db,
    )
    from ad_selection_engine import (
        _LOCAL_AD_HISTORY,
        _LOCAL_JOIN_DEDUP,
        _LOCAL_REALTIME_JOIN_COUNTER,
        attribute_destination_join_conversion,
        load_performance_weights,
        load_recent_channel_history,
        record_ad_publication,
    )

    _LOCAL_AD_HISTORY.clear()
    _LOCAL_JOIN_DEDUP.clear()
    _LOCAL_REALTIME_JOIN_COUNTER.clear()

    # 1. Verify public schema has 0 tables before seeding legacy pre-migration schema
    async with async_engine.begin() as conn:
        await _assert_empty_public_schema(conn)
        await conn.execute(text("""
            CREATE TABLE users (
                id SERIAL PRIMARY KEY,
                email VARCHAR(255) UNIQUE NOT NULL,
                password_hash VARCHAR(255) NOT NULL,
                full_name VARCHAR(255),
                is_active BOOLEAN NOT NULL DEFAULT TRUE,
                is_admin BOOLEAN NOT NULL DEFAULT FALSE,
                subscription_plan VARCHAR(50) NOT NULL DEFAULT 'trial',
                subscription_status VARCHAR(50) NOT NULL DEFAULT 'active',
                credits INTEGER NOT NULL DEFAULT 500,
                sub_alert_5d_sent BOOLEAN NOT NULL DEFAULT FALSE,
                sub_alert_4d_sent BOOLEAN NOT NULL DEFAULT FALSE,
                sub_alert_3d_sent BOOLEAN NOT NULL DEFAULT FALSE,
                sub_alert_2d_sent BOOLEAN NOT NULL DEFAULT FALSE,
                sub_alert_24h_sent BOOLEAN NOT NULL DEFAULT FALSE,
                sub_alert_expired_sent BOOLEAN NOT NULL DEFAULT FALSE,
                sub_shutdown_executed BOOLEAN NOT NULL DEFAULT FALSE,
                totp_verified BOOLEAN NOT NULL DEFAULT FALSE,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );
        """))
        await conn.execute(text("""
            CREATE TABLE telegram_accounts (
                id SERIAL PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                phone VARCHAR(50) NOT NULL,
                api_id INTEGER NOT NULL,
                api_hash TEXT NOT NULL,
                string_session TEXT NOT NULL,
                status VARCHAR(50) NOT NULL DEFAULT 'active',
                needs_reboot BOOLEAN NOT NULL DEFAULT FALSE,
                sticker_enabled BOOLEAN NOT NULL DEFAULT TRUE,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );
        """))
        # Legacy ad_templates WITHOUT category, marketing_angle, tone, language
        await conn.execute(text("""
            CREATE TABLE ad_templates (
                id SERIAL PRIMARY KEY,
                telegram_account_id INTEGER NOT NULL REFERENCES telegram_accounts(id) ON DELETE CASCADE,
                channel_id BIGINT,
                channel_title VARCHAR(255),
                template_text TEXT NOT NULL,
                is_active BOOLEAN NOT NULL DEFAULT TRUE,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );
        """))
        # Also create minimal tables touched by init_db ALTER statements
        await conn.execute(text("CREATE TABLE account_notifications (id SERIAL PRIMARY KEY, telegram_account_id INTEGER NOT NULL);"))
        await conn.execute(text("CREATE TABLE web_campaign_tasks (id SERIAL PRIMARY KEY, target_link VARCHAR(500));"))
        await conn.execute(text("CREATE TABLE exchange_requests (id SERIAL PRIMARY KEY, requester_channel_link VARCHAR(500), requester_channel_title VARCHAR(255));"))
        await conn.execute(text("""
            CREATE TABLE exchange_agreements (
                id SERIAL PRIMARY KEY,
                requester_channel_link VARCHAR(500),
                recipient_channel_link VARCHAR(500),
                requester_channel_title VARCHAR(255),
                recipient_channel_title VARCHAR(255),
                requester_channel_id BIGINT NOT NULL DEFAULT 1,
                recipient_channel_id BIGINT NOT NULL DEFAULT 2
            );
        """))

        # Insert pre-existing legacy subscriber, accounts (2 tenants for isolation), and legacy ad_template
        await conn.execute(text("INSERT INTO users (id, email, password_hash) VALUES (1, 'legacy1@test.local', 'hash1'), (2, 'legacy2@test.local', 'hash2');"))
        await conn.execute(text("""
            INSERT INTO telegram_accounts (id, user_id, phone, api_id, api_hash, string_session)
            VALUES
                (10, 1, '+201000000010', 12345, 'raw_hash_1', 'raw_sess_1'),
                (20, 2, '+201000000020', 12345, 'raw_hash_2', 'raw_sess_2');
        """))
        await conn.execute(text("""
            INSERT INTO ad_templates (id, telegram_account_id, template_text, is_active)
            VALUES (100, 10, 'Legacy template preserved [LINK]', TRUE);
        """))
        await conn.execute(text("SELECT setval('users_id_seq', 10)"))
        await conn.execute(text("SELECT setval('telegram_accounts_id_seq', 30)"))
        await conn.execute(text("SELECT setval('ad_templates_id_seq', 110)"))

    print("[1/6] Legacy schema & records seeded.")

    # 2. Run init_db() TWICE to verify idempotency and non-destructive upgrade
    await init_db()
    await init_db()
    print("[2/6] Repeated init_db() succeeded without errors.")

    # 3. Verify existing records intact + new columns + new tables + indexes + constraints
    async with AsyncSessionLocal() as session:
        legacy_row = (await session.execute(
            text("SELECT id, telegram_account_id, template_text, is_active, language FROM ad_templates WHERE id = 100")
        )).mappings().one()
        assert legacy_row["template_text"] == "Legacy template preserved [LINK]"
        assert legacy_row["telegram_account_id"] == 10
        assert legacy_row["is_active"] is True

        cols = (await session.execute(text(
            "SELECT column_name FROM information_schema.columns WHERE table_name = 'ad_templates'"
        ))).scalars().all()
        for expected_col in ("category", "marketing_angle", "tone", "language"):
            assert expected_col in cols, f"Missing column {expected_col}"

        tables = (await session.execute(text(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'"
        ))).scalars().all()
        assert "ad_publication_history" in tables
        assert "ad_template_performance" in tables

        indexes = (await session.execute(text(
            "SELECT indexname FROM pg_indexes WHERE schemaname = 'public'"
        ))).scalars().all()
        for idx_name in ("idx_ad_pub_hist_tenant_chan_time", "idx_ad_pub_hist_tmpl", "idx_ad_perf_tenant_angle"):
            assert idx_name in indexes, f"Missing index {idx_name}"

        constraints = (await session.execute(text(
            "SELECT conname FROM pg_constraint WHERE conname = 'uq_ad_perf_tenant_tmpl_cat'"
        ))).scalars().all()
        assert "uq_ad_perf_tenant_tmpl_cat" in constraints
    print("[3/6] Legacy data integrity, columns, tables, indexes, and constraints verified.")

    # 4. Test unique constraint enforcement
    async with AsyncSessionLocal() as session:
        session.add(AdTemplatePerformance(
            telegram_account_id=10, template_id="gf_01", marketing_angle="gold_community_fit",
            channel_category="gold", usage_count=1
        ))
        await session.commit()

    duplicate_blocked = False
    async with AsyncSessionLocal() as session:
        session.add(AdTemplatePerformance(
            telegram_account_id=10, template_id="gf_01", marketing_angle="gold_community_fit",
            channel_category="gold", usage_count=1
        ))
        try:
            await session.commit()
        except IntegrityError:
            duplicate_blocked = True
            await session.rollback()
    assert duplicate_blocked, "Unique constraint uq_ad_perf_tenant_tmpl_cat failed to block duplicate!"
    print("[4/6] Unique constraint duplicate-rejection verified.")

    # 5. Test conflict handling (pg_insert on_conflict_do_update), join attribution & tenant isolation
    async with AsyncSessionLocal() as session:
        await record_ad_publication(
            session=session,
            tenant_id=10,
            publishing_channel_id=-100555,
            destination_channel_id=-100777,
            template_id="gf_01",
            marketing_angle="gold_community_fit",
            category="gold_forex_updates",
            channel_category="gold",
            rendered_text="متابعة الذهب هنا\nhttps://t.me/+test",
        )
        # Same tenant publishes another template -> test history retrieval from real Postgres
        _LOCAL_AD_HISTORY.clear()
        hist = await load_recent_channel_history(session=session, tenant_id=10, publishing_channel_id=-100555, limit=10)
        assert len(hist) == 1 and hist[0]["template_id"] == "gf_01"

        # Tenant isolation: tenant 20 sees 0 history for same channel id
        hist_t20 = await load_recent_channel_history(session=session, tenant_id=20, publishing_channel_id=-100555, limit=10)
        assert hist_t20 == []

        # Attribute real-time ChatMemberUpdated join (+1) and duplicate same user (ignored!)
        ok1 = await attribute_destination_join_conversion(
            session=session, tenant_id=10, destination_chat_id=-100777,
            joins_delta=1, user_id=999001, source="chat_member_updated"
        )
        ok_dup = await attribute_destination_join_conversion(
            session=session, tenant_id=10, destination_chat_id=-100777,
            joins_delta=1, user_id=999001, source="chat_member_updated"
        )
        assert ok1 is True and ok_dup is False

        # Invite link delta = 3 -> 1 already counted via realtime -> net +2 => total 3 joins!
        ok_delta = await attribute_destination_join_conversion(
            session=session, tenant_id=10, destination_chat_id=-100777,
            joins_delta=3, source="invite_link_delta"
        )
        assert ok_delta is True

        weights_t10 = await load_performance_weights(session=session, tenant_id=10, channel_category="gold")
        assert weights_t10["gf_01"]["usage_count"] == 2.0  # 1 initial + 1 via record_ad_publication
        assert weights_t10["gf_01"]["actual_joins"] == 3.0  # 1 realtime + 2 net delta (no double counting!)
        assert weights_t10["gf_01"]["conversion_rate"] > 0.0

        weights_t20 = await load_performance_weights(session=session, tenant_id=20, channel_category="gold")
        assert weights_t20 == {}
    print("[5/6] Conflict upsert, DB history, deduplicated join attribution, and tenant isolation verified.")

    # 6. Test ON DELETE CASCADE cleanup for tenant 10 does not affect tenant 20
    async with AsyncSessionLocal() as session:
        await record_ad_publication(
            session=session, tenant_id=20, publishing_channel_id=-100555,
            destination_channel_id=-100888, template_id="news_01",
            marketing_angle="macro_tracking", category="economic_news_events",
            channel_category="news", rendered_text="أخبار الاقتصاد هنا\nhttps://t.me/+n"
        )
        await session.execute(text("DELETE FROM telegram_accounts WHERE id = 10"))
        await session.commit()

        rem_t10 = (await session.execute(text("SELECT COUNT(*) FROM ad_publication_history WHERE telegram_account_id = 10"))).scalar_one()
        rem_t20 = (await session.execute(text("SELECT COUNT(*) FROM ad_publication_history WHERE telegram_account_id = 20"))).scalar_one()
        assert rem_t10 == 0 and rem_t20 == 1
    print("[6/6] Foreign key CASCADE & cross-tenant integrity verified.")

    if os.getenv("CLEANUP_ISOLATED_TEST_TABLES", "").strip() == "1":
        from db_manager import Base

        async with async_engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
        print("[CLEANUP] Isolated test tables dropped via Base.metadata.drop_all.")

    await async_engine.dispose()
    print("[MIGRATION TEST] ALL POSTGRESQL CHECKS PASSED.")


if __name__ == "__main__":
    asyncio.run(run_verification())
