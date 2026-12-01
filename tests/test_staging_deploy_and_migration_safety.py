# -*- coding: utf-8 -*-
"""
Safety & regression tests for staging Docker build, staging deploy script,
and isolated PostgreSQL migration verification script.
"""

from __future__ import annotations

import asyncio
import pathlib
import sys
from unittest.mock import AsyncMock, MagicMock, patch

import paramiko
import pytest
import yaml

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import deploy_to_staging
import verify_ad_engine_pg_migration


# ---------------------------------------------------------------------------
# 1. docker-compose.staging.yml & Dockerfile / .dockerignore checks
# ---------------------------------------------------------------------------

def test_staging_compose_uses_build_and_commit_tagged_images():
    compose_path = REPO_ROOT / "docker-compose.staging.yml"
    data = yaml.safe_load(compose_path.read_text(encoding="utf-8"))

    services = data["services"]
    expected = {
        "staging_fastapi_api": "autotele-staging-fastapi:${DEPLOY_COMMIT_TAG:-staging}",
        "staging_core_worker": "autotele-staging-worker:${DEPLOY_COMMIT_TAG:-staging}",
    }

    for svc_name, expected_image in expected.items():
        svc = services[svc_name]
        assert svc["build"] == {"context": ".", "dockerfile": "Dockerfile"}
        assert svc["image"] == expected_image
        assert ":latest" not in svc["image"]
        assert "new_bot-" not in svc["image"]

        # Must NOT mount partial single-file Python overrides that shadow baked code
        for vol in svc.get("volumes", []):
            assert not str(vol).split(":")[0].endswith(".py"), (
                f"{svc_name} must not mount partial .py override: {vol}"
            )

        env_items = svc.get("environment", [])
        assert any(str(e).startswith("DEPLOY_COMMIT_TAG=") for e in env_items)
        assert any(str(e).startswith("DEPLOY_COMMIT_SHA=") for e in env_items)


def test_dockerfile_and_dockerignore_include_all_ad_engine_modules():
    dockerfile_text = (REPO_ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "COPY . ." in dockerfile_text

    dockerignore_lines = {
        line.strip()
        for line in (REPO_ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    }
    required_files = [
        "main_api.py",
        "worker.py",
        "db_manager.py",
        "cache_manager.py",
        "ad_template_library.py",
        "channel_intelligence.py",
        "ad_selection_engine.py",
        "permutation_ad_engine.py",
        ".deploy_commit",
    ]
    for fname in required_files:
        assert (REPO_ROOT / fname).exists() if fname != ".deploy_commit" else True
        assert fname not in dockerignore_lines
        assert "*.py" not in dockerignore_lines


# ---------------------------------------------------------------------------
# 2. scripts/deploy_to_staging.py safety checks
# ---------------------------------------------------------------------------

def test_deploy_to_staging_source_has_no_auto_add_or_hardcoded_develop_latest():
    src = (REPO_ROOT / "scripts" / "deploy_to_staging.py").read_text(encoding="utf-8")
    assert "AutoAddPolicy" not in src
    assert "RejectPolicy" in src
    assert "develop" not in src.lower()
    assert ":latest" not in src.lower()


def test_create_ssh_client_enforces_reject_policy_and_loads_known_hosts(tmp_path, monkeypatch):
    kh_file = tmp_path / "known_hosts"
    host_key = paramiko.RSAKey.generate(2048)
    kh_file.write_text(
        f"167.233.246.102 {host_key.get_name()} {host_key.get_base64()}\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("STAGING_SSH_KNOWN_HOSTS", str(kh_file))

    client = deploy_to_staging.create_ssh_client()
    try:
        assert isinstance(client._policy, paramiko.RejectPolicy)
        loaded = client.get_host_keys().lookup("167.233.246.102")
        assert loaded is not None
        assert host_key.get_name() in loaded
    finally:
        client.close()


def test_create_ssh_client_fails_if_configured_known_hosts_missing(tmp_path, monkeypatch):
    missing = tmp_path / "does_not_exist_known_hosts"
    monkeypatch.setenv("STAGING_SSH_KNOWN_HOSTS", str(missing))

    with pytest.raises(FileNotFoundError):
        deploy_to_staging.create_ssh_client()


def test_connect_staging_ssh_rejects_unverified_host_key_and_supports_key_auth(tmp_path, monkeypatch):
    kh_file = tmp_path / "known_hosts"
    kh_file.write_text("", encoding="utf-8")
    key_file = tmp_path / "id_ed25519"
    key_file.write_text("dummy-private-key", encoding="utf-8")

    monkeypatch.setenv("STAGING_SSH_KNOWN_HOSTS", str(kh_file))
    monkeypatch.setenv("STAGING_SSH_KEY_PATH", str(key_file))

    fake_client = MagicMock(spec=paramiko.SSHClient)
    fake_client.connect.side_effect = paramiko.SSHException(
        "Server '167.233.246.102' not found in known_hosts"
    )

    with patch.object(deploy_to_staging, "create_ssh_client", return_value=fake_client):
        with pytest.raises(RuntimeError, match="host key verification or connection failed"):
            deploy_to_staging.connect_staging_ssh(host="167.233.246.102", user="root")

    fake_client.connect.assert_called_once()
    call_kwargs = fake_client.connect.call_args.kwargs
    assert call_kwargs["key_filename"] == str(key_file)
    assert call_kwargs["password"] is None
    fake_client.close.assert_called_once()


def test_resolve_target_commit_via_git_rev_parse(monkeypatch):
    monkeypatch.setenv("DEPLOY_COMMIT", "HEAD")
    full_sha, short_sha = deploy_to_staging.resolve_target_commit()
    assert len(full_sha) == 40
    assert short_sha == full_sha[:12]

    with pytest.raises(ValueError):
        deploy_to_staging.resolve_target_commit(commit="HEAD; rm -rf /")


def test_build_remote_deploy_commands_checks_out_commit_bakes_tag_and_verifies_modules():
    full_sha = "a" * 40
    short_sha = full_sha[:12]
    cmds = deploy_to_staging.build_remote_deploy_commands(
        commit_sha=full_sha,
        short_sha=short_sha,
        branch="feature/advanced-ad-template-engine",
    )
    joined = "\n".join(cmds)

    assert f"git checkout --detach {full_sha}" in joined
    assert f"DEPLOY_COMMIT_TAG={short_sha}" in joined
    assert "docker compose -f docker-compose.staging.yml build" in joined
    assert "docker compose -f docker-compose.staging.yml up -d --remove-orphans" in joined
    assert f"autotele-staging-fastapi:{short_sha}" in joined
    assert f"autotele-staging-worker:{short_sha}" in joined
    for mod in (
        "ad_template_library",
        "channel_intelligence",
        "ad_selection_engine",
        "permutation_ad_engine",
    ):
        assert mod in joined


# ---------------------------------------------------------------------------
# 3. scripts/verify_ad_engine_pg_migration.py safety checks
# ---------------------------------------------------------------------------

def test_migration_verifier_has_no_drop_schema_public_cascade():
    src = (REPO_ROOT / "scripts" / "verify_ad_engine_pg_migration.py").read_text(encoding="utf-8")
    assert "DROP SCHEMA" not in src.upper()


def test_migration_verifier_requires_allow_flag(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://postgres:pw@localhost:5432/test_ad_mig")
    monkeypatch.delenv("ALLOW_ISOLATED_MIGRATION_TEST", raising=False)

    with pytest.raises(RuntimeError, match="ALLOW_ISOLATED_MIGRATION_TEST=1"):
        verify_ad_engine_pg_migration._assert_isolated_db_url()

    monkeypatch.setenv("ALLOW_ISOLATED_MIGRATION_TEST", "0")
    with pytest.raises(RuntimeError, match="ALLOW_ISOLATED_MIGRATION_TEST=1"):
        verify_ad_engine_pg_migration._assert_isolated_db_url()


@pytest.mark.parametrize(
    "db_name",
    ["ad_exchange", "ad_exchange_staging", "postgres", "saas_db", "prod_copy", "staging_v2"],
)
def test_migration_verifier_rejects_non_test_or_protected_db_names(monkeypatch, db_name):
    monkeypatch.setenv("ALLOW_ISOLATED_MIGRATION_TEST", "1")
    monkeypatch.setenv(
        "DATABASE_URL",
        f"postgresql+asyncpg://postgres:pw@localhost:5432/{db_name}",
    )

    with pytest.raises(RuntimeError, match="SAFETY BLOCK"):
        verify_ad_engine_pg_migration._assert_isolated_db_url()


@pytest.mark.parametrize("db_name", ["test_ad_engine", "isolated_ad_engine_mig"])
def test_migration_verifier_allows_isolated_test_db_names(monkeypatch, db_name):
    monkeypatch.setenv("ALLOW_ISOLATED_MIGRATION_TEST", "1")
    url = f"postgresql+asyncpg://postgres:pw@localhost:5432/{db_name}"
    monkeypatch.setenv("DATABASE_URL", url)

    assert verify_ad_engine_pg_migration._assert_isolated_db_url() == url


def test_migration_verifier_aborts_if_public_schema_has_existing_tables():
    non_empty_result = MagicMock()
    non_empty_result.scalars.return_value.all.return_value = ["users", "ad_templates"]
    conn_non_empty = AsyncMock()
    conn_non_empty.execute = AsyncMock(return_value=non_empty_result)

    with pytest.raises(RuntimeError, match="0 tables"):
        asyncio.run(verify_ad_engine_pg_migration._assert_empty_public_schema(conn_non_empty))

    empty_result = MagicMock()
    empty_result.scalars.return_value.all.return_value = []
    conn_empty = AsyncMock()
    conn_empty.execute = AsyncMock(return_value=empty_result)

    asyncio.run(verify_ad_engine_pg_migration._assert_empty_public_schema(conn_empty))


# ---------------------------------------------------------------------------
# 4. Staging physical isolation & Redis Pub/Sub environment namespacing
# ---------------------------------------------------------------------------

def test_staging_compose_physically_isolates_redis_postgres_and_network():
    compose_path = REPO_ROOT / "docker-compose.staging.yml"
    raw_text = compose_path.read_text(encoding="utf-8")
    data = yaml.safe_load(raw_text)

    services = data["services"]
    assert "staging_redis" in services
    assert "staging_postgres_db" in services

    # Isolated network (no external shared production network)
    networks = data["networks"]
    assert "teleauto_internal_network" not in networks
    assert "staging_internal_network" in networks
    assert networks["staging_internal_network"].get("external") is not True
    assert networks["staging_internal_network"]["name"] == "staging_teleauto_internal_network"

    # Zero references to production Redis, Postgres host, or prod network anywhere in compose file
    assert "redis_cache" not in raw_text
    assert "new_bot_teleauto_internal_network" not in raw_text
    assert "@postgres_db:" not in raw_text

    # Dedicated Staging Redis service & port
    redis_svc = services["staging_redis"]
    assert redis_svc["container_name"] == "staging_redis"
    assert redis_svc["networks"] == ["staging_internal_network"]
    assert "127.0.0.1:6385:6379" in redis_svc["ports"]

    # Dedicated Staging Postgres service & port
    pg_svc = services["staging_postgres_db"]
    assert pg_svc["container_name"] == "staging_postgres"
    assert pg_svc["networks"] == ["staging_internal_network"]
    assert "127.0.0.1:5435:5432" in pg_svc["ports"]

    # App containers use dedicated Redis, dedicated Postgres, and staging: Pub/Sub prefix
    for app_svc_name in ("staging_fastapi_api", "staging_core_worker"):
        svc = services[app_svc_name]
        assert svc["networks"] == ["staging_internal_network"]
        env_map = {}
        for item in svc["environment"]:
            k, v = str(item).split("=", 1)
            env_map[k] = v
        assert "staging_redis:6379" in env_map["REDIS_URL"]
        assert "STAGING_REDIS_URL" in env_map["REDIS_URL"]
        assert "staging_postgres_db:5432" in env_map["DATABASE_URL"]
        assert "ad_exchange_staging" in env_map["DATABASE_URL"]
        assert env_map["PUBSUB_CHANNEL_PREFIX"].endswith(":-staging:}")


def test_pubsub_channel_namespacing_and_default_backward_compatibility(monkeypatch):
    import cache_manager

    # Default / empty prefix keeps production channel names unchanged
    monkeypatch.delenv("PUBSUB_CHANNEL_PREFIX", raising=False)
    monkeypatch.setattr(cache_manager, "PUBSUB_CHANNEL_PREFIX", "")
    assert cache_manager.pubsub_channel("saas_tenant_commands") == "saas_tenant_commands"
    assert cache_manager.pubsub_channel("saas_admin_broadcast") == "saas_admin_broadcast"
    assert cache_manager.pubsub_channel("tenant:11:live_events") == "tenant:11:live_events"

    # Staging prefix namespaces every Pub/Sub channel (with or without trailing colon)
    monkeypatch.setenv("PUBSUB_CHANNEL_PREFIX", "staging:")
    assert cache_manager.pubsub_channel("saas_tenant_commands") == "staging:saas_tenant_commands"
    assert cache_manager.pubsub_channel("saas_admin_broadcast") == "staging:saas_admin_broadcast"
    assert cache_manager.pubsub_channel("saas_otp_channel") == "staging:saas_otp_channel"
    assert cache_manager.pubsub_channel("saas_user_notifications") == "staging:saas_user_notifications"
    assert cache_manager.pubsub_channel("saas_live_logs") == "staging:saas_live_logs"
    assert cache_manager.pubsub_channel("tenant:11:live_events") == "staging:tenant:11:live_events"
    # Idempotent if called twice
    assert cache_manager.pubsub_channel("staging:saas_tenant_commands") == "staging:saas_tenant_commands"

    monkeypatch.setenv("PUBSUB_CHANNEL_PREFIX", "staging")
    assert cache_manager.pubsub_channel("saas_tenant_commands") == "staging:saas_tenant_commands"


def test_no_raw_unprefixed_pubsub_channels_remain_in_app_code():
    import re

    pubsub_channels = [
        "saas_tenant_commands",
        "saas_admin_broadcast",
        "saas_otp_channel",
        "saas_user_notifications",
        "saas_live_logs",
    ]
    for fname in ("main_api.py", "worker.py", "status_bot.py"):
        src = (REPO_ROOT / fname).read_text(encoding="utf-8")
        for ch in pubsub_channels:
            # Find any quoted occurrence not wrapped in pubsub_channel("...")
            for m in re.finditer(rf'["\']{ch}["\']', src):
                prefix_ctx = src[max(0, m.start() - 35):m.start()]
                if "logger." in prefix_ctx:
                    continue
                assert "pubsub_channel(" in prefix_ctx, (
                    f"{fname}: raw unprefixed Pub/Sub channel {ch!r} near: {prefix_ctx!r}"
                )
        for m in re.finditer(r'f["\']tenant:\{[^}]+\}:live_events["\']', src):
            prefix_ctx = src[max(0, m.start() - 35):m.start()]
            assert "pubsub_channel(" in prefix_ctx, (
                f"{fname}: raw tenant live_events channel near: {prefix_ctx!r}"
            )


def test_deploy_commands_enforce_staging_isolation_checks():
    full_sha = "b" * 40
    short_sha = full_sha[:12]
    joined = "\n".join(
        deploy_to_staging.build_remote_deploy_commands(commit_sha=full_sha, short_sha=short_sha)
    )
    assert "staging_redis" in joined
    assert "redis_cache" in joined  # asserted as forbidden in remote verify_py
    assert "staging_postgres_db" in joined
    assert "PUBSUB_CHANNEL_PREFIX" in joined
    assert "staging_teleauto_internal_network" in joined
