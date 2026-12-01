# -*- coding: utf-8 -*-
"""
Hardened Staging Deployment Script for AutoTele SaaS.

Deploys an explicit, verified Git commit to the staging host using strict SSH
host-key verification (paramiko.RejectPolicy), builds commit-tagged staging
Docker images from Dockerfile (without partial :ro module overrides), and
verifies inside the running containers that the ad-engine modules are
importable and baked commit metadata matches.
"""

from __future__ import annotations

import argparse
import getpass
import json
import os
import re
import shlex
import subprocess
import sys
from typing import List, Optional, Tuple

import paramiko

STAGING_DIR = os.getenv("STAGING_REMOTE_DIR", "/root/staging_bot")
STAGING_COMPOSE_FILE = "docker-compose.staging.yml"
AD_ENGINE_MODULES = (
    "ad_template_library",
    "channel_intelligence",
    "ad_selection_engine",
    "permutation_ad_engine",
    "db_manager",
    "cache_manager",
)
STAGING_CONTAINERS = (
    ("staging_fastapi_api", "autotele-staging-fastapi"),
    ("staging_core_worker", "autotele-staging-worker"),
)
_SHA40_RE = re.compile(r"^[0-9a-f]{40}$")
_SAFE_REF_RE = re.compile(r"^[A-Za-z0-9._/\-~^]+$")


def _load_env_password() -> Optional[str]:
    password = os.getenv("STAGING_VPS_PASSWORD") or os.getenv("DEPLOY_PASSWORD")
    if password:
        return password

    env_file = os.path.join(os.path.dirname(__file__), "..", ".env")
    if os.path.exists(env_file):
        with open(env_file, "r", encoding="utf-8") as f:
            for line in f:
                stripped = line.strip()
                if stripped.startswith("STAGING_VPS_PASSWORD=") or stripped.startswith("DEPLOY_PASSWORD="):
                    return stripped.split("=", 1)[1].strip().strip('"').strip("'")
    return None


def resolve_target_commit(
    commit: Optional[str] = None,
    branch: Optional[str] = None,
) -> Tuple[str, str]:
    """Resolve and verify the exact target Git commit SHA via git rev-parse."""
    raw_ref = (commit or os.getenv("DEPLOY_COMMIT") or branch or "HEAD").strip()
    if not raw_ref or not _SAFE_REF_RE.match(raw_ref):
        raise ValueError(f"Invalid git target ref: {raw_ref!r}")

    proc = subprocess.run(
        ["git", "rev-parse", "--verify", f"{raw_ref}^{{commit}}"],
        capture_output=True,
        text=True,
        check=True,
    )
    full_sha = proc.stdout.strip().lower()
    if not _SHA40_RE.match(full_sha):
        raise RuntimeError(f"Unexpected git rev-parse output: {full_sha!r}")
    short_sha = full_sha[:12]
    return full_sha, short_sha


def create_ssh_client(known_hosts_path: Optional[str] = None) -> paramiko.SSHClient:
    """Create a Paramiko SSHClient enforcing strict host-key verification."""
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.RejectPolicy())
    ssh.load_system_host_keys()

    user_known_hosts = os.path.expanduser("~/.ssh/known_hosts")
    if os.path.isfile(user_known_hosts):
        ssh.load_host_keys(user_known_hosts)

    custom_known_hosts = (known_hosts_path or os.getenv("STAGING_SSH_KNOWN_HOSTS") or "").strip()
    if custom_known_hosts:
        expanded_kh = os.path.expanduser(custom_known_hosts)
        if not os.path.isfile(expanded_kh):
            raise FileNotFoundError(
                f"STAGING_SSH_KNOWN_HOSTS file not found: {expanded_kh}"
            )
        ssh.load_host_keys(expanded_kh)

    return ssh


def connect_staging_ssh(
    host: str,
    user: str,
    port: int = 22,
    password: Optional[str] = None,
    key_path: Optional[str] = None,
    known_hosts_path: Optional[str] = None,
) -> paramiko.SSHClient:
    """Connect to the staging host using strict host-key checks and key or password auth."""
    ssh = create_ssh_client(known_hosts_path=known_hosts_path)

    resolved_key = (key_path or os.getenv("STAGING_SSH_KEY_PATH") or "").strip()
    if resolved_key:
        resolved_key = os.path.expanduser(resolved_key)
        if not os.path.isfile(resolved_key):
            ssh.close()
            raise FileNotFoundError(f"STAGING_SSH_KEY_PATH not found: {resolved_key}")

    resolved_password = password
    if not resolved_key and not resolved_password:
        resolved_password = _load_env_password()
    if not resolved_key and not resolved_password:
        if sys.stdin.isatty():
            resolved_password = getpass.getpass(f"Enter VPS password for {user}@{host}: ")
        else:
            ssh.close()
            raise RuntimeError(
                "No SSH credentials provided: set STAGING_SSH_KEY_PATH or STAGING_VPS_PASSWORD."
            )

    key_passphrase = os.getenv("STAGING_SSH_KEY_PASSPHRASE") or None

    try:
        ssh.connect(
            hostname=host,
            port=port,
            username=user,
            password=resolved_password if not resolved_key else None,
            key_filename=resolved_key or None,
            passphrase=key_passphrase if resolved_key else None,
            timeout=20,
            look_for_keys=False,
            allow_agent=False,
        )
    except (paramiko.BadHostKeyException, paramiko.SSHException) as exc:
        ssh.close()
        raise RuntimeError(
            f"SSH host key verification or connection failed for {host}:{port}: {exc}. "
            "Ensure the host key is present in known_hosts or STAGING_SSH_KNOWN_HOSTS."
        ) from exc

    return ssh


def build_remote_deploy_commands(
    commit_sha: str,
    short_sha: str,
    branch: Optional[str] = None,
    staging_dir: str = STAGING_DIR,
) -> List[str]:
    """Build remote shell commands to checkout exact commit, build, start, and verify."""
    q_dir = shlex.quote(staging_dir)
    q_sha = shlex.quote(commit_sha)
    q_short = shlex.quote(short_sha)
    q_compose = shlex.quote(STAGING_COMPOSE_FILE)

    fetch_cmd = f"git fetch origin {shlex.quote(branch)}" if branch else "git fetch --all --tags"

    metadata_payload = json.dumps(
        {"commit_sha": commit_sha, "commit_tag": short_sha},
        separators=(",", ":"),
    )
    q_metadata = shlex.quote(metadata_payload)

    verify_py = (
        "import json, os, cache_manager; "
        f"mods = {list(AD_ENGINE_MODULES)!r}; "
        "[__import__(m) for m in mods]; "
        "meta = json.load(open('/app/.deploy_commit', encoding='utf-8')); "
        f"assert meta.get('commit_sha') == {commit_sha!r}, f'Baked SHA mismatch: {{meta}}'; "
        f"assert meta.get('commit_tag') == {short_sha!r}, f'Baked tag mismatch: {{meta}}'; "
        f"assert os.getenv('DEPLOY_COMMIT_TAG') == {short_sha!r}, 'DEPLOY_COMMIT_TAG mismatch'; "
        f"assert os.getenv('DEPLOY_COMMIT_SHA') == {commit_sha!r}, 'DEPLOY_COMMIT_SHA mismatch'; "
        "redis_url = os.getenv('REDIS_URL', ''); "
        "assert 'staging_redis' in redis_url and 'redis_cache' not in redis_url, f'Unsafe REDIS_URL: {redis_url}'; "
        "db_url = os.getenv('DATABASE_URL', ''); "
        "assert 'staging_postgres_db' in db_url and 'ad_exchange_staging' in db_url and '@postgres_db:' not in db_url and not db_url.rstrip('/').endswith('/ad_exchange'), f'Unsafe DATABASE_URL: {db_url}'; "
        "prefix = os.getenv('PUBSUB_CHANNEL_PREFIX', ''); "
        "assert prefix == 'staging:', f'Unsafe PUBSUB_CHANNEL_PREFIX: {prefix!r}'; "
        "assert cache_manager.pubsub_channel('saas_tenant_commands') == 'staging:saas_tenant_commands', 'PubSub prefix not active'; "
        "print('VERIFIED', meta['commit_tag'], 'modules:', len(mods), 'isolated:', redis_url, prefix)"
    )
    q_verify_py = shlex.quote(verify_py)

    commands = [
        (
            f"cd {q_dir} && {fetch_cmd} && git checkout --detach {q_sha} && "
            f"actual_sha=$(git rev-parse HEAD) && "
            f"[ \"$actual_sha\" = {q_sha} ] || {{ echo \"Commit mismatch: $actual_sha != \" {q_sha}; exit 1; }}"
        ),
        (
            f"cd {q_dir} && "
            f"(printf '%s\\n' {q_metadata} > .deploy_commit && "
            f"trap 'rm -f .deploy_commit' EXIT && "
            f"DEPLOY_COMMIT_TAG={q_short} DEPLOY_COMMIT_SHA={q_sha} "
            f"docker compose -f {q_compose} build)"
        ),
        (
            f"cd {q_dir} && "
            f"DEPLOY_COMMIT_TAG={q_short} DEPLOY_COMMIT_SHA={q_sha} "
            f"docker compose -f {q_compose} up -d --remove-orphans"
        ),
    ]

    for container_name, image_repo in STAGING_CONTAINERS:
        expected_image = f"{image_repo}:{short_sha}"
        commands.append(
            f"actual_img=$(docker inspect --format '{{{{.Config.Image}}}}' {shlex.quote(container_name)}) && "
            f"[ \"$actual_img\" = {shlex.quote(expected_image)} ] || "
            f"{{ echo \"Image mismatch for {container_name}: $actual_img != \" {shlex.quote(expected_image)}; exit 1; }}"
        )
        commands.append(
            f"actual_net=$(docker inspect --format '{{{{json .NetworkSettings.Networks}}}}' {shlex.quote(container_name)}) && "
            "case \"$actual_net\" in *\"staging_teleauto_internal_network\"*) ;; *) echo \"Network mismatch: $actual_net\"; exit 1;; esac && "
            "case \"$actual_net\" in *\"new_bot_teleauto_internal_network\"*) echo \"Unsafe prod network attached: $actual_net\"; exit 1;; esac"
        )
        commands.append(
            f"docker exec {shlex.quote(container_name)} python -c {q_verify_py}"
        )

    commands.extend([
        "sleep 3 && curl -fsS http://127.0.0.1:8005/health",
        f"cd {q_dir} && docker compose -f {q_compose} ps",
    ])
    return commands


def _exec_remote(ssh: paramiko.SSHClient, cmd: str) -> str:
    print(f"--> Running: {cmd}")
    _, stdout, stderr = ssh.exec_command(cmd)
    exit_code = stdout.channel.recv_exit_status()
    out = stdout.read().decode("utf-8", errors="replace")
    err = stderr.read().decode("utf-8", errors="replace")
    if out:
        print(out)
    if err:
        print("ERR:", err)
    if exit_code != 0:
        raise RuntimeError(f"Remote command failed with exit code {exit_code}: {cmd}")
    return out


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Deploy verified commit to AutoTele staging.")
    parser.add_argument(
        "--commit",
        default=None,
        help="Explicit Git commit SHA or ref to deploy (defaults to DEPLOY_COMMIT env or HEAD).",
    )
    parser.add_argument(
        "--branch",
        default=None,
        help="Optional Git branch name to push/fetch before checking out the exact commit.",
    )
    parser.add_argument(
        "--push",
        action="store_true",
        help="Push --branch to origin before deploying on staging.",
    )
    parser.add_argument(
        "--known-hosts",
        default=None,
        help="Optional path to known_hosts file (overrides STAGING_SSH_KNOWN_HOSTS).",
    )
    parser.add_argument(
        "--ssh-key",
        default=None,
        help="Optional path to SSH private key (overrides STAGING_SSH_KEY_PATH).",
    )
    return parser.parse_args(argv)


def run_staging_deploy(argv: Optional[List[str]] = None) -> Tuple[str, str]:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    args = parse_args(argv)
    commit_sha, short_sha = resolve_target_commit(commit=args.commit, branch=args.branch)

    if args.push:
        if not args.branch:
            raise ValueError("--push requires --branch so no branch name is hardcoded.")
        print(f"=== 1. Pushing branch {args.branch} to origin ===")
        subprocess.run(["git", "push", "origin", args.branch], check=True)

    host = os.getenv("STAGING_VPS_HOST", "167.233.246.102")
    user = os.getenv("STAGING_VPS_USER", "root")
    port = int(os.getenv("STAGING_VPS_PORT", "22"))

    print(f"=== 2. Deploying commit {commit_sha} (tag {short_sha}) to staging ({host}) ===")
    ssh = connect_staging_ssh(
        host=host,
        user=user,
        port=port,
        key_path=args.ssh_key,
        known_hosts_path=args.known_hosts,
    )
    try:
        for cmd in build_remote_deploy_commands(
            commit_sha=commit_sha,
            short_sha=short_sha,
            branch=args.branch,
        ):
            _exec_remote(ssh, cmd)
    finally:
        ssh.close()

    print(f"\nStaging deployed commit {short_sha} successfully at http://{host}:3005")
    return commit_sha, short_sha


if __name__ == "__main__":
    run_staging_deploy()
