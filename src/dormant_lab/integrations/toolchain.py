"""Detect local firmware artifacts, RE libraries, compiler toolchain, and USB readiness."""
from __future__ import annotations

import hashlib
import importlib.util
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from dormant_lab.paths import (
    A6700_APPFW_PATH,
    BASELINE_PROBE_SO,
    EXPECTED_A6700_APPFW_SHA256,
    EXPECTED_FX30_APPFW_SHA256,
    FX30_APPFW_PATH,
    WILDCARD_COMMON_H,
)

try:
    from a6700fw.transport import transport_self_check
    from a6700fw.usb_driver import list_sony_driver_states
except ImportError:
    transport_self_check = None
    list_sony_driver_states = None


@dataclass(frozen=True)
class ToolStatus:
    name: str
    ok: bool
    detail: str
    install_hint: str = ""


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fp:
        for chunk in iter(lambda: fp.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _check_binary(name: str, path: Path, expected_sha: str, verify_hash: bool) -> ToolStatus:
    if not path.is_file():
        return ToolStatus(name=name, ok=False, detail=f"Missing: {path}")
    size = path.stat().st_size
    if not verify_hash:
        return ToolStatus(name=name, ok=True, detail=f"Present ({size:,} B) at {path.name}")
    sha = _sha256_file(path)
    ok = sha == expected_sha
    detail = f"{size:,} B · SHA-256 {'MATCH' if ok else 'MISMATCH'} ({sha[:14]}...)"
    return ToolStatus(name=name, ok=ok, detail=detail)


def _check_zig() -> ToolStatus:
    zig = shutil.which("zig")
    if not zig:
        return ToolStatus(
            name="Zig Compiler (AArch64 .so)",
            ok=False,
            detail="Not found on PATH",
            install_hint="winget install zig.zig",
        )
    try:
        out = subprocess.check_output([zig, "version"], text=True, timeout=5).strip()
        return ToolStatus(name="Zig Compiler (AArch64 .so)", ok=True, detail=f"zig {out} ({zig})")
    except Exception as exc:
        return ToolStatus(name="Zig Compiler (AArch64 .so)", ok=False, detail=str(exc))


def _check_py_mod(label: str, module_name: str, pip_name: str) -> ToolStatus:
    found = importlib.util.find_spec(module_name) is not None
    return ToolStatus(
        name=label,
        ok=found,
        detail="Installed in current Python venv" if found else "Not installed",
        install_hint="" if found else f"pip install {pip_name}",
    )


def collect_preflight(*, verify_hashes: bool = False) -> list[ToolStatus]:
    items: list[ToolStatus] = [
        _check_binary("a6700 FW 2.00 appFw.so", A6700_APPFW_PATH, EXPECTED_A6700_APPFW_SHA256, verify_hashes),
        _check_binary("FX30 FW 6.01 appFw.so", FX30_APPFW_PATH, EXPECTED_FX30_APPFW_SHA256, verify_hashes),
        ToolStatus(
            name="Freestanding C Header (a6700_common.h)",
            ok=WILDCARD_COMMON_H.is_file(),
            detail=str(WILDCARD_COMMON_H) if WILDCARD_COMMON_H.is_file() else "Not found in parent tools/sources",
        ),
        ToolStatus(
            name="Baseline Read-Only Probe (a6700_probe_ro.so)",
            ok=BASELINE_PROBE_SO.is_file(),
            detail=f"Ready ({BASELINE_PROBE_SO.stat().st_size:,} B)" if BASELINE_PROBE_SO.is_file() else "Not found",
        ),
        _check_zig(),
        _check_py_mod("Capstone (ARM64 Disassembler)", "capstone", "capstone"),
        _check_py_mod("Unicorn (ARM64 CPU Emulator)", "unicorn", "unicorn"),
        _check_py_mod("pyelftools (ELF Analysis)", "elftools", "pyelftools"),
    ]

    if transport_self_check is not None:
        try:
            tx = transport_self_check()
            items.append(
                ToolStatus(
                    name="Sony Jiritsu USB Transport",
                    ok=bool(tx.get("ok")),
                    detail=f"MSC {tx['msc_pid']} -> Service {tx['service_pid']} ({tx['prefix']})",
                )
            )
        except Exception as exc:
            items.append(ToolStatus(name="Sony Jiritsu USB Transport", ok=False, detail=str(exc)))
    else:
        items.append(
            ToolStatus(
                name="Sony Jiritsu USB Transport",
                ok=False,
                detail="Parent a6700fw package not on PYTHONPATH (launch via Open Dormant Lab.cmd)",
            )
        )

    if list_sony_driver_states is not None:
        try:
            drv = list_sony_driver_states()
            if drv.get("service_present"):
                detail = "Camera connected in Service 0x0336 mode"
                ok = True
            elif drv.get("present_msc_pids"):
                pids = ", ".join(drv["present_msc_pids"])
                ok = bool(drv.get("ready_for_ram_mods"))
                detail = f"Camera connected in MSC {pids} ({'libusb ready' if ok else 'switch MSC driver to WinUSB in AlphaDeck'})"
            else:
                ok = bool(drv.get("service_staged_winusb") or drv.get("service_staged_libusb0"))
                detail = "No camera plugged in (" + ("0336 driver staged" if ok else "stage 0336 driver in AlphaDeck") + ")"
            items.append(ToolStatus(name="Camera USB Link", ok=ok, detail=detail))
        except Exception as exc:
            items.append(ToolStatus(name="Camera USB Link", ok=False, detail=str(exc)))

    return items
