"""Single data-access module for per-workspace feature test status, notes, and run logs."""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from dormant_lab.paths import DEFAULT_BODY_ID, DEFAULT_WORKSPACE_ID, RUN_LOGS_DIR, TEST_RESULTS_PATH

VALID_STATUSES: tuple[str, ...] = (
    "UNTESTED",
    "OFFLINE_OK",
    "RO_PROBE_OK",
    "RAM_PASS",
    "RAM_FAIL",
    "CP_BLOCKED",
)


@dataclass(frozen=True)
class FeatureRecord:
    feature_id: str
    status: str
    notes: str
    updated_at: str
    last_log_path: str


def _bucket_key(workspace_id: str, body_id: str) -> str:
    return f"{workspace_id}::{body_id}"


def _read_raw(path: Path) -> dict:
    if not path.is_file():
        return {"schema_version": 1, "workspaces": {}}
    return json.loads(path.read_text(encoding="utf-8"))


def _write_raw(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def load_workspace_records(
    *,
    workspace_id: str = DEFAULT_WORKSPACE_ID,
    body_id: str = DEFAULT_BODY_ID,
    store_path: Path = TEST_RESULTS_PATH,
) -> dict[str, FeatureRecord]:
    raw = _read_raw(store_path)
    bucket = raw.get("workspaces", {}).get(_bucket_key(workspace_id, body_id), {})
    out: dict[str, FeatureRecord] = {}
    for fid, entry in bucket.items():
        out[fid] = FeatureRecord(
            feature_id=fid,
            status=str(entry.get("status", "UNTESTED")),
            notes=str(entry.get("notes", "")),
            updated_at=str(entry.get("updated_at", "")),
            last_log_path=str(entry.get("last_log_path", "")),
        )
    return out


def save_feature_record(
    feature_id: str,
    *,
    status: str,
    notes: str,
    last_log_path: str = "",
    workspace_id: str = DEFAULT_WORKSPACE_ID,
    body_id: str = DEFAULT_BODY_ID,
    store_path: Path = TEST_RESULTS_PATH,
) -> FeatureRecord:
    if status not in VALID_STATUSES:
        raise ValueError(f"Invalid status {status!r}; expected one of {VALID_STATUSES}")
    raw = _read_raw(store_path)
    ws_map = raw.setdefault("workspaces", {})
    key = _bucket_key(workspace_id, body_id)
    bucket = ws_map.setdefault(key, {})
    prev = bucket.get(feature_id, {})
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    entry = {
        "status": status,
        "notes": notes,
        "updated_at": now,
        "last_log_path": last_log_path or str(prev.get("last_log_path", "")),
    }
    bucket[feature_id] = entry
    _write_raw(store_path, raw)
    return FeatureRecord(
        feature_id=feature_id,
        status=entry["status"],
        notes=entry["notes"],
        updated_at=entry["updated_at"],
        last_log_path=entry["last_log_path"],
    )


def save_run_log(label: str, content: str, *, runs_dir: Path = RUN_LOGS_DIR) -> Path:
    runs_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    out = runs_dir / f"{stamp}_{label}.txt"
    out.write_text(content, encoding="utf-8")
    return out
