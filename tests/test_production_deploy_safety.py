# -*- coding: utf-8 -*-
"""
Safety & regression tests for Production Docker Compose configuration and
scripts/deploy_to_production.py.
"""

from __future__ import annotations

import pathlib
import shlex
import subprocess
import sys
from unittest.mock import MagicMock, patch

import paramiko
import pytest
import yaml

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import deploy_to_production


# ---------------------------------------------------------------------------
# 1. docker-compose.yml production hardening checks
# ---------------------------------------------------------------------------

def test_production_compose_preserves_topology_ports_limits_and_frontend():
    compose_path = REPO_ROOT / "docker-compose.yml"
    raw_text = compose_path.read_text(encoding="utf-8")
    data = yaml.safe_load(raw_text)

    services = data["services"]
    assert services["postgres_db"]["container_name"] == "saas_postgres"
    assert "127.0.0.1:5433:5432" in services["postgres_db"]["ports"]
    assert services["postgres_db"]["mem_limit"] == "384m"
    assert services["postgres_db"]["healthcheck"]["interval"] == "60s"
    assert services["postgres_db"]["healthcheck"]["timeout"] == "10s"
    assert services["postgres_db"]["healthcheck"]["retries"] == 3

    assert services["redis_cache"]["container_name"] == "saas_redis"
    assert "127.0.0.1:6380:6379" in services["redis_cache"]["ports"]
    assert services["redis_cache"]["mem_limit"] == "128m"
    assert services["redis_cache"]["healthcheck"]["interval"] == "60s"
    assert services["redis_cache"]["healthcheck"]["retries"] == 3

    assert services["fastapi_api"]["container_name"] == "saas_fastapi_api"
    assert "127.0.0.1:8001:8000" in services["fastapi_api"]["ports"]
    assert services["fastapi_api"]["mem_limit"] == "512m"
    assert services["fastapi_api"]["healthcheck"]["interval"] == "60s"
    assert services["fastapi_api"]["healthcheck"]["timeout"] == "10s"
    assert services["fastapi_api"]["healthcheck"]["retries"] == 3

    assert services["core_worker"]["container_name"] == "saas_core_worker"
    assert services["core_worker"]["mem_limit"] == "1536m"

    assert services["frontend_ui"]["container_name"] == "saas_frontend"
    assert "127.0.0.1:3000:80" in services["frontend_ui"]["ports"]
    assert services["frontend_ui"]["mem_limit"] == "64m"
    assert services["frontend_ui"]["volumes"] == [
        "./frontend:/usr/share/nginx/html:ro",
        "./frontend/default.conf:/etc/nginx/conf.d/default.conf:ro",
    ]

    # No staging contamination anywhere in production compose
    for forbidden in (
        "staging_redis",
        "staging_postgres_db",
        "ad_exchange_staging",
        "staging_teleauto_internal_network",
    ):
        assert forbidden not in raw_text


def test_production_compose_removes_py_mounts_and_uses_commit_tagged_images():
    compose_path = REPO_ROOT / "docker-compose.yml"
    data = yaml.safe_load(compose_path.read_text(encoding="utf-8"))
    services = data["services"]

    expected = {
        "fastapi_api": "autotele-prod-fastapi:${DEPLOY_COMMIT_TAG:-prod}",
        "core_worker": "autotele-prod-worker:${DEPLOY_COMMIT_TAG:-prod}",
    }

    for svc_name, expected_image in expected.items():
        svc = services[svc_name]
        assert svc["image"] == expected_image
        assert ":latest" not in svc["image"]

        volumes = svc.get("volumes", [])
        assert volumes == ["./uploads:/app/uploads:rw"]
        for vol in volumes:
            assert ".py" not in str(vol), f"{svc_name} must not mount .py files: {vol}"

        env_items = [str(e) for e in svc.get("environment", [])]
        assert "DEPLOY_COMMIT_TAG=${DEPLOY_COMMIT_TAG:-prod}" in env_items
        assert "DEPLOY_COMMIT_SHA=${DEPLOY_COMMIT_SHA:-unknown}" in env_items
        assert "PUBSUB_CHANNEL_PREFIX=${PUBSUB_CHANNEL_PREFIX:-}" in env_items


# ---------------------------------------------------------------------------
# 2. scripts/deploy_to_production.py static & guard checks
# ---------------------------------------------------------------------------

def test_deploy_to_production_source_forbids_unsafe_patterns():
    src = (REPO_ROOT / "scripts" / "deploy_to_production.py").read_text(encoding="utf-8")
    assert "AutoAddPolicy" not in src
    assert "RejectPolicy" in src
    assert "develop" not in src.lower()
    assert "git pull" not in src.lower()
    assert "--force" not in src.lower()
    assert "push -f" not in src.lower()
    assert ":latest" not in src.lower()


def test_production_deploy_blocked_without_allow_env(monkeypatch):
    monkeypatch.delenv("ALLOW_PRODUCTION_DEPLOY", raising=False)
    with pytest.raises(SystemExit) as exc_info:
        deploy_to_production.run_production_deploy([])
    assert exc_info.value.code == 1

    monkeypatch.setenv("ALLOW_PRODUCTION_DEPLOY", "false")
    with pytest.raises(SystemExit) as exc_info2:
        deploy_to_production.run_production_deploy([])
    assert exc_info2.value.code == 1


# ---------------------------------------------------------------------------
# 3. Commit resolution & main-branch enforcement
# ---------------------------------------------------------------------------

def test_resolve_target_commit_via_git_rev_parse(monkeypatch):
    monkeypatch.setenv("DEPLOY_COMMIT", "HEAD")
    full_sha, short_sha = deploy_to_production.resolve_target_commit()
    assert len(full_sha) == 40
    assert full_sha == full_sha.lower()
    assert short_sha == full_sha[:12]

    with pytest.raises(ValueError):
        deploy_to_production.resolve_target_commit(commit="HEAD; rm -rf /")


def test_assert_commit_on_main_rejects_invalid_and_unmerged_commits():
    with pytest.raises(ValueError):
        deploy_to_production.assert_commit_on_main("not-a-sha")

    # Mock git merge-base failing (unmerged branch commit)
    fake_fail = subprocess.CompletedProcess(
        args=["git", "merge-base", "--is-ancestor", "c" * 40, "origin/main"],
        returncode=1,
        stdout="",
        stderr="",
    )
    with patch.object(deploy_to_production.subprocess, "run", return_value=fake_fail):
        with pytest.raises(RuntimeError, match="not an ancestor of origin/main"):
            deploy_to_production.assert_commit_on_main("c" * 40)


def test_assert_commit_on_main_checks_exact_main_match_unless_overridden():
    target_sha = "d" * 40
    other_sha = "e" * 40

    def fake_run(cmd, **_kwargs):
        if cmd[:3] == ["git", "merge-base", "--is-ancestor"]:
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
        if cmd[:3] == ["git", "rev-parse", "--verify"]:
            return subprocess.CompletedProcess(cmd, 0, stdout=f"{other_sha}\n", stderr="")
        raise AssertionError(f"Unexpected command: {cmd}")

    with patch.object(deploy_to_production.subprocess, "run", side_effect=fake_run):
        with pytest.raises(RuntimeError, match="does not match target commit"):
            deploy_to_production.assert_commit_on_main(target_sha)

        # Overridden for historical rollback test
        deploy_to_production.assert_commit_on_main(target_sha, require_main_match=False)

    def fake_run_matching(cmd, **_kwargs):
        if cmd[:3] == ["git", "merge-base", "--is-ancestor"]:
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
        if cmd[:3] == ["git", "rev-parse", "--verify"]:
            return subprocess.CompletedProcess(cmd, 0, stdout=f"{target_sha}\n", stderr="")
        raise AssertionError(f"Unexpected command: {cmd}")

    with patch.object(deploy_to_production.subprocess, "run", side_effect=fake_run_matching):
        deploy_to_production.assert_commit_on_main(target_sha)


def test_assert_commit_on_main_blocks_unmerged_head_against_real_repo():
    head_proc = subprocess.run(
        ["git", "rev-parse", "--verify", "HEAD^{commit}"],
        capture_output=True,
        text=True,
        check=True,
    )
    head_sha = head_proc.stdout.strip().lower()
    origin_main_proc = subprocess.run(
        ["git", "rev-parse", "--verify", "origin/main^{commit}"],
        capture_output=True,
        text=True,
        check=True,
    )
    origin_main_sha = origin_main_proc.stdout.strip().lower()

    if head_sha != origin_main_sha:
        # Unmerged feature branch HEAD must fail
        ancestor = subprocess.run(
            ["git", "merge-base", "--is-ancestor", head_sha, "origin/main"],
            capture_output=True,
            text=True,
            check=False,
        )
        if ancestor.returncode != 0:
            with pytest.raises(RuntimeError, match="SAFETY BLOCK"):
                deploy_to_production.assert_commit_on_main(head_sha)


# ---------------------------------------------------------------------------
# 4. SSH RejectPolicy, known_hosts, key/password auth, no credential logging
# ---------------------------------------------------------------------------

def test_create_ssh_client_enforces_reject_policy_and_loads_known_hosts(tmp_path, monkeypatch):
    kh_file = tmp_path / "known_hosts"
    host_key = paramiko.RSAKey.generate(2048)
    kh_file.write_text(
        f"167.233.246.102 {host_key.get_name()} {host_key.get_base64()}\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("PROD_SSH_KNOWN_HOSTS", str(kh_file))

    client = deploy_to_production.create_ssh_client()
    try:
        assert isinstance(client._policy, paramiko.RejectPolicy)
        loaded = client.get_host_keys().lookup("167.233.246.102")
        assert loaded is not None
        assert host_key.get_name() in loaded
    finally:
        client.close()


def test_create_ssh_client_fails_if_known_hosts_missing(tmp_path, monkeypatch):
    missing = tmp_path / "missing_known_hosts"
    monkeypatch.setenv("PROD_SSH_KNOWN_HOSTS", str(missing))

    with pytest.raises(FileNotFoundError):
        deploy_to_production.create_ssh_client()


def test_connect_production_ssh_rejects_unverified_host_and_supports_key_auth(tmp_path, monkeypatch):
    kh_file = tmp_path / "known_hosts"
    kh_file.write_text("", encoding="utf-8")
    key_file = tmp_path / "id_ed25519"
    key_file.write_text("dummy-private-key", encoding="utf-8")

    monkeypatch.setenv("PROD_SSH_KNOWN_HOSTS", str(kh_file))
    monkeypatch.setenv("PROD_SSH_KEY_PATH", str(key_file))

    fake_client = MagicMock(spec=paramiko.SSHClient)
    fake_client.connect.side_effect = paramiko.SSHException(
        "Server '167.233.246.102' not found in known_hosts"
    )

    with patch.object(deploy_to_production, "create_ssh_client", return_value=fake_client):
        with pytest.raises(RuntimeError, match="host key verification or connection failed"):
            deploy_to_production.connect_production_ssh(host="167.233.246.102", user="root")

    fake_client.connect.assert_called_once()
    call_kwargs = fake_client.connect.call_args.kwargs
    assert call_kwargs["key_filename"] == str(key_file)
    assert call_kwargs["password"] is None
    assert call_kwargs["look_for_keys"] is False
    assert call_kwargs["allow_agent"] is False
    fake_client.close.assert_called_once()


def test_connect_production_ssh_never_logs_password(tmp_path, monkeypatch, capsys):
    kh_file = tmp_path / "known_hosts"
    kh_file.write_text("", encoding="utf-8")
    secret_pw = "SuperSecretProdPassword123!"
    monkeypatch.setenv("PROD_SSH_KNOWN_HOSTS", str(kh_file))
    monkeypatch.delenv("PROD_SSH_KEY_PATH", raising=False)
    monkeypatch.setenv("PROD_VPS_PASSWORD", secret_pw)

    fake_client = MagicMock(spec=paramiko.SSHClient)
    with patch.object(deploy_to_production, "create_ssh_client", return_value=fake_client):
        client = deploy_to_production.connect_production_ssh(host="167.233.246.102", user="root")
        assert client is fake_client

    captured = capsys.readouterr()
    assert secret_pw not in captured.out
    assert secret_pw not in captured.err


# ---------------------------------------------------------------------------
# 5. Remote command builder & run_production_deploy flow
# ---------------------------------------------------------------------------

def test_build_remote_deploy_commands_checks_exact_sha_isolation_and_health():
    full_sha = "a" * 40
    short_sha = full_sha[:12]
    cmds = deploy_to_production.build_remote_deploy_commands(
        commit_sha=full_sha,
        short_sha=short_sha,
    )
    joined = "\n".join(cmds)

    # 1) Exact detached checkout in /root/new_bot
    assert f"cd /root/new_bot && git fetch origin main && git checkout --detach {full_sha}" in joined
    assert f'[ "$actual_sha" = {full_sha} ]' in joined

    # 2) Trap cleanup for .deploy_commit + build with empty PUBSUB_CHANNEL_PREFIX
    assert "trap 'rm -f .deploy_commit' EXIT" in joined
    assert f'"commit_sha":"{full_sha}","commit_tag":"{short_sha}"' in joined
    assert (
        f"DEPLOY_COMMIT_TAG={short_sha} DEPLOY_COMMIT_SHA={full_sha} PUBSUB_CHANNEL_PREFIX= "
        "docker compose -f docker-compose.yml build"
    ) in joined

    # 3) Up -d --remove-orphans
    assert (
        f"DEPLOY_COMMIT_TAG={short_sha} DEPLOY_COMMIT_SHA={full_sha} PUBSUB_CHANNEL_PREFIX= "
        "docker compose -f docker-compose.yml up -d --remove-orphans"
    ) in joined

    # 4) Container inspections & module/isolation checks
    assert f"autotele-prod-fastapi:{short_sha}" in joined
    assert f"autotele-prod-worker:{short_sha}" in joined
    assert "saas_fastapi_api" in joined
    assert "saas_core_worker" in joined
    assert "teleauto_internal_network" in joined
    assert "staging_teleauto_internal_network" in joined

    for mod in (
        "ad_template_library",
        "channel_intelligence",
        "ad_selection_engine",
        "permutation_ad_engine",
        "db_manager",
        "cache_manager",
    ):
        assert mod in joined

    assert "/app/.deploy_commit" in joined
    assert "redis_cache" in joined
    assert "staging_redis" in joined
    assert "postgres_db" in joined
    assert "staging_postgres_db" in joined
    assert "PUBSUB_CHANNEL_PREFIX" in joined

    docker_exec_cmds = [c for c in cmds if c.startswith("docker exec ")]
    assert len(docker_exec_cmds) == 2
    for exec_cmd in docker_exec_cmds:
        tokens = shlex.split(exec_cmd)
        assert tokens[0:4] == ["docker", "exec", tokens[2], "python"]
        assert tokens[4] == "-c"
        py_snippet = tokens[5]
        assert "os.getenv('PUBSUB_CHANNEL_PREFIX', '')" in py_snippet
        assert "assert prefix == ''" in py_snippet
        assert "cache_manager.pubsub_channel('saas_tenant_commands') == 'saas_tenant_commands'" in py_snippet
        assert "assert 'redis_cache' in redis_url and 'staging_redis' not in redis_url" in py_snippet
        assert "assert 'postgres_db' in db_url and 'staging_postgres_db' not in db_url" in py_snippet

    # 5) Safe read-only checks
    assert "sleep 3 && curl -fsS http://127.0.0.1:8001/health" in joined
    assert "curl -fsS http://127.0.0.1:3000/health" in joined
    assert "cd /root/new_bot && docker compose -f docker-compose.yml ps" in joined


def test_run_production_deploy_executes_verified_flow_and_closes_ssh(monkeypatch):
    monkeypatch.setenv("ALLOW_PRODUCTION_DEPLOY", "true")
    target_sha = "f" * 40
    short_sha = target_sha[:12]

    fake_ssh = MagicMock(spec=paramiko.SSHClient)
    mock_stdout = MagicMock()
    mock_stdout.channel.recv_exit_status.return_value = 0
    mock_stdout.read.return_value = b"ok\n"
    mock_stderr = MagicMock()
    mock_stderr.read.return_value = b""
    fake_ssh.exec_command.return_value = (MagicMock(), mock_stdout, mock_stderr)

    with (
        patch.object(deploy_to_production, "resolve_target_commit", return_value=(target_sha, short_sha)),
        patch.object(deploy_to_production, "assert_commit_on_main") as mock_assert_main,
        patch.object(deploy_to_production, "connect_production_ssh", return_value=fake_ssh) as mock_connect,
    ):
        out_sha, out_short = deploy_to_production.run_production_deploy([
            "--commit", target_sha,
            "--known-hosts", "/tmp/kh",
            "--ssh-key", "/tmp/key",
        ])

    assert (out_sha, out_short) == (target_sha, short_sha)
    mock_assert_main.assert_called_once_with(target_sha)
    mock_connect.assert_called_once_with(
        host="167.233.246.102",
        user="root",
        port=22,
        key_path="/tmp/key",
        known_hosts_path="/tmp/kh",
    )
    assert fake_ssh.exec_command.call_count == 12
    fake_ssh.close.assert_called_once()
