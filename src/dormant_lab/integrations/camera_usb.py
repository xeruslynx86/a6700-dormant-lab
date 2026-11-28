"""Zero-flash Jiritsu USB execution bridge for 1-by-1 feature probing and RAM testing.

Enforces strict safety before opening USB:
  - Validates ELF64/AArch64, DT_INIT != 0, DT_NEEDED == 0, < 64 KB, zero flash markers.
  - Refuses to proceed if stale files exist in /tmp/jiritsu/.
  - Always cleans /tmp/jiritsu/ in a finally block.
  - Saves every raw camera report to data/runs/.
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from dormant_lab.domain.payload_verify import verify_ram_payload
from dormant_lab.persistence.store import save_run_log

try:
    from a6700fw.transport import (
        ALLOWED_CHANNEL_FILES,
        RESULT_NAME,
        STAGE_NAME,
        TRIGGER_NAME,
        LiveJiritsuSession,
    )
except ImportError:
    ALLOWED_CHANNEL_FILES = ("stage.so", "libJit.so", "rampatch.result")
    STAGE_NAME = "stage.so"
    TRIGGER_NAME = "libJit.so"
    RESULT_NAME = "rampatch.result"
    LiveJiritsuSession = None

Report = Callable[[str], None]


def _noop(_: str) -> None:
    pass


def _cleanup(ch, report: Report) -> list[str]:
    cleaned: list[str] = []
    for fn in (TRIGGER_NAME, STAGE_NAME, RESULT_NAME):
        try:
            if ch.read(fn, missing=True) is not None:
                ch.remove(fn)
                gone = ch.read(fn, missing=True) is None
                if gone:
                    cleaned.append(fn)
                report(f"[CLEAN] /tmp/jiritsu/{fn} removed={gone}")
        except Exception as exc:
            report(f"[WARN] Cleanup failed for /tmp/jiritsu/{fn}: {exc}")
    return cleaned


def clean_camera_channel(report: Report = _noop) -> dict:
    if LiveJiritsuSession is None:
        raise RuntimeError("Sony Jiritsu transport unavailable. Launch via Open Dormant Lab.cmd.")
    removed: list[str] = []
    report("Connecting to camera to clean /tmp/jiritsu/...")
    with LiveJiritsuSession() as ch:
        for fn in ALLOWED_CHANNEL_FILES:
            if ch.read(fn, missing=True) is not None:
                ch.remove(fn)
                removed.append(fn)
                report(f"[CLEAN] Removed /tmp/jiritsu/{fn}")
            else:
                report(f"[OK] /tmp/jiritsu/{fn} already clean")
    return {"ok": True, "removed": removed}


def run_verified_payload(
    so_path: Path,
    label: str,
    report: Report = _noop,
) -> dict:
    """Verify a .so payload offline, run it over Jiritsu, save log, and clean channel."""
    if LiveJiritsuSession is None:
        raise RuntimeError("Sony Jiritsu transport unavailable. Launch via Open Dormant Lab.cmd.")

    chk = verify_ram_payload(so_path)
    report(f"[PREFLIGHT OK] {chk.file} ({chk.size:,} B, DT_INIT={chk.dt_init}, sha256={chk.sha256[:16]}...)")
    blob = so_path.read_bytes()

    report(f"Opening Jiritsu USB session for {label}...")
    with LiveJiritsuSession() as ch:
        stale = [fn for fn in ALLOWED_CHANNEL_FILES if ch.read(fn, missing=True) is not None]
        if stale:
            raise RuntimeError(f"Leftover files in /tmp/jiritsu/: {stale}. Click 'Clean /tmp/jiritsu/' first.")
        try:
            raw_res, _ = ch.run_module(
                blob=blob,
                stage_name=STAGE_NAME,
                out_name=RESULT_NAME,
                trigger_name=TRIGGER_NAME,
                force=False,
            )
            text = raw_res.decode("utf-8", "replace") if raw_res else "(empty report)"
            log_path = save_run_log(label, text)
            report(f"[LOG] Saved raw report to {log_path}")
            for line in text.splitlines():
                if line.strip():
                    report(f"  {line}")
            ok = (
                bool(text.strip())
                and "RESULT=FAIL" not in text
                and "RESULT=ABORT" not in text
                and "MISMATCH" not in text
            )
        finally:
            _cleanup(ch, report)

    return {
        "ok": ok,
        "log_path": str(log_path),
        "report_text": text,
    }
