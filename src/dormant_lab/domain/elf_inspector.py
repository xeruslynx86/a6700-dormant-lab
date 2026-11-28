"""Offline ELF64 PT_LOAD VA->offset mapper and appFw.so preimage inspector.

Pure read-only analysis — never modifies binaries and never talks to USB.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path

from dormant_lab.domain.catalog import RamFeature
from dormant_lab.paths import A6700_APPFW_PATH

PT_LOAD = 1
ELF_MAGIC = b"\x7fELF"


@dataclass(frozen=True)
class LoadSegment:
    file_off: int
    vaddr: int
    filesz: int
    memsz: int
    flags: int


@dataclass(frozen=True)
class SiteCheckResult:
    label: str
    elf_va_hex: str
    file_off_hex: str
    expected_hex: str
    actual_hex: str
    ok: bool
    note: str = ""


@dataclass(frozen=True)
class InspectionReport:
    feature_id: str
    appfw_path: str
    all_sites_ok: bool
    site_checks: tuple[SiteCheckResult, ...]
    matched_prms: tuple[str, ...]
    matched_haita: tuple[str, ...]
    matched_bkids: tuple[str, ...]
    error: str = ""


def parse_pt_load_segments(elf_path: Path) -> list[LoadSegment]:
    with elf_path.open("rb") as fp:
        ehdr = fp.read(64)
        if len(ehdr) < 64 or ehdr[:4] != ELF_MAGIC or ehdr[4] != 2:
            raise ValueError(f"{elf_path} is not a valid ELF64 binary")
        e_phoff = struct.unpack_from("<Q", ehdr, 32)[0]
        e_phentsize, e_phnum = struct.unpack_from("<HH", ehdr, 54)
        fp.seek(e_phoff)
        ph_raw = fp.read(e_phentsize * e_phnum)

    segs: list[LoadSegment] = []
    for idx in range(e_phnum):
        p_type, p_flags, p_off, p_vaddr, _p_paddr, p_filesz, p_memsz, _align = struct.unpack_from(
            "<IIQQQQQQ", ph_raw, idx * e_phentsize
        )
        if p_type == PT_LOAD:
            segs.append(LoadSegment(p_off, p_vaddr, p_filesz, p_memsz, p_flags))
    return segs


def va_to_file_offset(segments: list[LoadSegment], elf_va: int) -> int:
    for seg in segments:
        if seg.vaddr <= elf_va < seg.vaddr + seg.filesz:
            return seg.file_off + (elf_va - seg.vaddr)
    raise ValueError(f"ELF VA 0x{elf_va:08x} is not mapped in any file-backed PT_LOAD segment")


_ID_BYTES = frozenset(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_")


def _scan_symbols(raw: bytes, terms: tuple[str, ...], limit: int = 24) -> tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
    prms: set[str] = set()
    haita: set[str] = set()
    bkids: set[str] = set()
    n = len(raw)
    for term in terms:
        for needle in {term.encode("ascii"), term.lower().encode("ascii"), term.upper().encode("ascii")}:
            if not needle:
                continue
            pos = 0
            while True:
                idx = raw.find(needle, pos)
                if idx < 0:
                    break
                start = idx
                while start > 0 and raw[start - 1] in _ID_BYTES:
                    start -= 1
                end = idx + len(needle)
                while end < n and raw[end] in _ID_BYTES:
                    end += 1
                pos = end
                token = raw[start:end]
                if token.startswith(b"PRM_HAITA_"):
                    haita.add(token.decode("ascii"))
                elif token.startswith(b"PRM_"):
                    prms.add(token.decode("ascii"))
                elif token.startswith(b"BKID_APP_"):
                    bkids.add(token.decode("ascii"))
                if len(prms) >= limit and len(haita) >= limit and len(bkids) >= limit:
                    break
    return (
        tuple(sorted(prms)[:limit]),
        tuple(sorted(haita)[:limit]),
        tuple(sorted(bkids)[:limit]),
    )


def inspect_feature_in_appfw(
    feature: RamFeature,
    appfw_path: Path = A6700_APPFW_PATH,
    *,
    raw_cache: bytes | None = None,
) -> InspectionReport:
    """Verify every cataloged PID entry & extra byte site against stock a6700 appFw.so."""
    if not appfw_path.is_file():
        return InspectionReport(
            feature_id=feature.id,
            appfw_path=str(appfw_path),
            all_sites_ok=False,
            site_checks=(),
            matched_prms=(),
            matched_haita=(),
            matched_bkids=(),
            error=f"Extracted a6700 appFw.so not found at {appfw_path}",
        )

    segments = parse_pt_load_segments(appfw_path)
    checks: list[SiteCheckResult] = []
    all_ok = True

    with appfw_path.open("rb") as fp:
        for p in feature.pids:
            # In Sony's disabled table at 0x03f17178, each entry is (u32 pid, u32 flag).
            # flag_va points to the flag u32; pid u32 sits immediately at flag_va - 4.
            try:
                entry_off = va_to_file_offset(segments, p.flag_va - 4)
                fp.seek(entry_off)
                got_pid, got_flag = struct.unpack("<II", fp.read(8))
                ok = (got_pid == p.pid) and (got_flag == p.before)
                all_ok = all_ok and ok
                checks.append(
                    SiteCheckResult(
                        label=f"PID {p.pid_hex} ({p.prm})",
                        elf_va_hex=p.flag_va_hex,
                        file_off_hex=f"0x{entry_off + 4:08x}",
                        expected_hex=f"pid=0x{p.pid:04x}, flag=0x{p.before:02x}",
                        actual_hex=f"pid=0x{got_pid:04x}, flag=0x{got_flag:02x}",
                        ok=ok,
                        note="Disabled PID table entry verified" if ok else "PREIMAGE MISMATCH",
                    )
                )
            except ValueError as exc:
                all_ok = False
                checks.append(
                    SiteCheckResult(
                        label=f"PID {p.pid_hex} ({p.prm})",
                        elf_va_hex=p.flag_va_hex,
                        file_off_hex="UNMAPPED",
                        expected_hex=f"0x{p.before:02x}",
                        actual_hex="ERR",
                        ok=False,
                        note=str(exc),
                    )
                )

        for site in feature.extra_byte_sites:
            try:
                foff = va_to_file_offset(segments, site.elf_va)
                fp.seek(foff)
                got_b = fp.read(1)[0]
                ok = got_b == site.before
                all_ok = all_ok and ok
                checks.append(
                    SiteCheckResult(
                        label=site.tag,
                        elf_va_hex=site.elf_va_hex,
                        file_off_hex=f"0x{foff:08x}",
                        expected_hex=f"0x{site.before:02x}",
                        actual_hex=f"0x{got_b:02x}",
                        ok=ok,
                        note=site.note,
                    )
                )
            except ValueError as exc:
                all_ok = False
                checks.append(
                    SiteCheckResult(
                        label=site.tag,
                        elf_va_hex=site.elf_va_hex,
                        file_off_hex="UNMAPPED",
                        expected_hex=f"0x{site.before:02x}",
                        actual_hex="ERR",
                        ok=False,
                        note=str(exc),
                    )
                )

    raw = raw_cache if raw_cache is not None else appfw_path.read_bytes()
    prms, haita, bkids = _scan_symbols(raw, feature.search_terms)
    return InspectionReport(
        feature_id=feature.id,
        appfw_path=str(appfw_path),
        all_sites_ok=all_ok,
        site_checks=tuple(checks),
        matched_prms=prms,
        matched_haita=haita,
        matched_bkids=bkids,
    )
