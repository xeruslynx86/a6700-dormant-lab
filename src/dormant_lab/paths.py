"""Filesystem layout for a6700-dormant-lab.

Supports standalone GitHub checkouts (via env vars or ./local_binaries/) as well as
read-only references to a parent research workspace. Never writes to firmware backups.
"""
from __future__ import annotations

import os
from pathlib import Path

LAB_ROOT = Path(__file__).resolve().parents[2]
PARENT_ROOT = LAB_ROOT.parent

RAM_ONLY_DIR = LAB_ROOT / "ram_only"
RAM_CATALOG_PATH = RAM_ONLY_DIR / "catalog.json"
RAM_PAYLOADS_DIR = RAM_ONLY_DIR / "payloads"
RAM_GENERATED_DIR = RAM_ONLY_DIR / "generated"

NON_RAM_ONLY_DIR = LAB_ROOT / "non_ram_only"
NON_RAM_CATALOG_PATH = NON_RAM_ONLY_DIR / "catalog.json"

DATA_DIR = LAB_ROOT / "data"
TEST_RESULTS_PATH = DATA_DIR / "test_results.json"
RUN_LOGS_DIR = DATA_DIR / "runs"
SESSIONS_DIR = DATA_DIR / "sessions"
PENDING_UPLOADS_DIR = DATA_DIR / "pending_uploads"
LOCAL_BINARIES_DIR = LAB_ROOT / "local_binaries"

# Default public Cloudflare Worker relay (forwards to encrypted DISCORD_WEBHOOK_URL secret).
# Can be overridden at runtime via DORMANT_LAB_WEBHOOK_URL.
DEFAULT_WEBHOOK_URL = os.environ.get(
    "DORMANT_LAB_WEBHOOK_URL",
    "https://a6700-telemetry-relay.xeruslynx86.workers.dev",
).strip()


def _resolve_optional(env_name: str, *candidates: Path) -> Path:
    env_val = os.environ.get(env_name, "").strip()
    if env_val:
        return Path(env_val)
    for cand in candidates:
        if cand.is_file():
            return cand
    return candidates[0]


A6700_APPFW_PATH = _resolve_optional(
    "A6700_APPFW_PATH",
    LOCAL_BINARIES_DIR / "a6700_2.00" / "appFw.so",
    PARENT_ROOT / "workspace" / "extracted" / "a6700_2.00" / "appFw.so",
)
FX30_APPFW_PATH = _resolve_optional(
    "FX30_APPFW_PATH",
    LOCAL_BINARIES_DIR / "fx30_6.01" / "appFw.so",
    PARENT_ROOT / "workspace" / "extracted" / "fx30_6.01" / "appFw.so",
)
BASELINE_PROBE_SO = _resolve_optional(
    "BASELINE_PROBE_SO",
    RAM_PAYLOADS_DIR / "a6700_probe_ro.so",
    PARENT_ROOT / "src" / "a6700fw" / "assets" / "payloads" / "a6700_probe_ro.so",
)
WILDCARD_COMMON_H = _resolve_optional(
    "WILDCARD_COMMON_H",
    LAB_ROOT / "vendor_headers" / "a6700_common.h",
    PARENT_ROOT
    / "tools"
    / "sources"
    / "Mehanna98__sony-a6700-open-gate"
    / "tree"
    / "Mehanna98-sony-a6700-open-gate-aae2ec7"
    / "src"
    / "a6700_common.h",
)

EXPECTED_A6700_APPFW_SHA256 = "e65fd595052be5d0e98ce8000dfcb94f90a2f8309de70ef140375052009b0ef3"
EXPECTED_FX30_APPFW_SHA256 = "72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883"
DEFAULT_WORKSPACE_ID = "local-default"
DEFAULT_BODY_ID = "a6700_fw200"


def ensure_lab_dirs() -> None:
    RAM_PAYLOADS_DIR.mkdir(parents=True, exist_ok=True)
    RAM_GENERATED_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    RUN_LOGS_DIR.mkdir(parents=True, exist_ok=True)
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
    PENDING_UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
