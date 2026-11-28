"""Strict offline ELF64/AArch64 zero-flash verifier for Jiritsu RAM payloads."""
from __future__ import annotations

import hashlib
import struct
from dataclasses import dataclass
from pathlib import Path

MAX_PAYLOAD_BYTES = 65536
FORBIDDEN_FLASH_MARKERS: tuple[bytes, ...] = (
    b"/dev/nflash",
    b"/cp/cpapp",
    b"/setting/BACKUP",
)
ELF_MAGIC = b"\x7fELF"
ELFCLASS64 = 2
ELFDATA2LSB = 1
ET_DYN = 3
EM_AARCH64 = 183
PT_DYNAMIC = 2
DT_NULL = 0
DT_NEEDED = 1
DT_INIT = 12


@dataclass(frozen=True)
class PayloadVerification:
    file: str
    path: Path
    size: int
    sha256: str
    dt_init: str
    dt_needed: int
    ok: bool
    error: str = ""


def verify_ram_payload(path: Path) -> PayloadVerification:
    """Validate that a .so payload is a freestanding AArch64 Jiritsu module with zero flash paths."""
    if not path.is_file():
        raise ValueError(f"{path.name}: file not found ({path})")
    data = path.read_bytes()
    size = len(data)
    if size == 0 or size >= MAX_PAYLOAD_BYTES:
        raise ValueError(f"{path.name}: size {size} out of safe range (1..{MAX_PAYLOAD_BYTES - 1})")
    if size < 64 or data[:4] != ELF_MAGIC:
        raise ValueError(f"{path.name}: not an ELF binary")
    if data[4] != ELFCLASS64 or data[5] != ELFDATA2LSB:
        raise ValueError(f"{path.name}: expected ELF64 little-endian")
    e_type, e_machine = struct.unpack_from("<HH", data, 16)
    if e_type != ET_DYN or e_machine != EM_AARCH64:
        raise ValueError(f"{path.name}: expected ET_DYN/EM_AARCH64 (got type={e_type}, machine={e_machine})")

    e_phoff = struct.unpack_from("<Q", data, 32)[0]
    e_phentsize, e_phnum = struct.unpack_from("<HH", data, 54)
    if e_phentsize < 56 or e_phoff + e_phentsize * e_phnum > size:
        raise ValueError(f"{path.name}: malformed ELF program headers")

    pt_dynamic: tuple[int, int] | None = None
    for idx in range(e_phnum):
        off = e_phoff + idx * e_phentsize
        p_type, _flags, p_off, _vaddr, _paddr, p_filesz, _memsz, _align = struct.unpack_from("<IIQQQQQQ", data, off)
        if p_type == PT_DYNAMIC:
            pt_dynamic = (p_off, p_filesz)
            break
    if pt_dynamic is None:
        raise ValueError(f"{path.name}: missing PT_DYNAMIC segment")

    dyn_off, dyn_sz = pt_dynamic
    dt_init = 0
    dt_needed = 0
    for pos in range(dyn_off, dyn_off + dyn_sz - 15, 16):
        tag, val = struct.unpack_from("<qQ", data, pos)
        if tag == DT_NULL:
            break
        if tag == DT_INIT:
            dt_init = val
        elif tag == DT_NEEDED:
            dt_needed += 1

    if dt_init == 0:
        raise ValueError(f"{path.name}: missing DT_INIT entry point")
    if dt_needed != 0:
        raise ValueError(f"{path.name}: has {dt_needed} DT_NEEDED external dependencies (must be 0)")

    for marker in FORBIDDEN_FLASH_MARKERS:
        if marker in data:
            raise ValueError(f"{path.name}: forbidden flash-path marker {marker!r} detected")

    return PayloadVerification(
        file=path.name,
        path=path,
        size=size,
        sha256=hashlib.sha256(data).hexdigest(),
        dt_init=hex(dt_init),
        dt_needed=dt_needed,
        ok=True,
    )
