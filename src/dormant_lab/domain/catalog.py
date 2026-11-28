"""Structured loaders for separated RAM-only viable and Non-RAM-only feature catalogs."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from dormant_lab.paths import NON_RAM_CATALOG_PATH, RAM_CATALOG_PATH


@dataclass(frozen=True)
class PidEntry:
    pid: int
    pid_hex: str
    flag_va: int
    flag_va_hex: str
    before: int
    after: int
    prm: str
    values: int


@dataclass(frozen=True)
class ByteSite:
    tag: str
    elf_va: int
    elf_va_hex: str
    before: int
    after: int
    note: str


@dataclass(frozen=True)
class RamFeature:
    id: str
    rank: int
    title: str
    grade: str
    fx30_status: str
    risk: str
    summary: str
    why_ram_viable: str
    open_unknowns: str
    nvram_revert_note: str
    pids: tuple[PidEntry, ...]
    extra_byte_sites: tuple[ByteSite, ...]
    cpp_evidence: tuple[str, ...]
    search_terms: tuple[str, ...]


@dataclass(frozen=True)
class NonRamFeature:
    id: str
    bucket: str
    title: str
    a6700_evidence: str
    fx30_comparison: str
    why_not_ram_flag: str
    alternative_path: str


def _parse_hex(val: str) -> int:
    return int(str(val).strip(), 16)


def load_ram_features(catalog_path: Path = RAM_CATALOG_PATH) -> list[RamFeature]:
    doc = json.loads(catalog_path.read_text(encoding="utf-8"))
    items: list[RamFeature] = []
    for raw in doc.get("features", []):
        pids = tuple(
            PidEntry(
                pid=_parse_hex(p["pid"]),
                pid_hex=str(p["pid"]),
                flag_va=_parse_hex(p["flag_va"]),
                flag_va_hex=str(p["flag_va"]),
                before=_parse_hex(p["before"]),
                after=_parse_hex(p["after"]),
                prm=str(p["prm"]),
                values=int(p.get("values", 0)),
            )
            for p in raw.get("pids", [])
        )
        sites = tuple(
            ByteSite(
                tag=str(s["tag"]),
                elf_va=_parse_hex(s["elf_va"]),
                elf_va_hex=str(s["elf_va"]),
                before=_parse_hex(s["before"]),
                after=_parse_hex(s["after"]),
                note=str(s.get("note", "")),
            )
            for s in raw.get("extra_byte_sites", [])
        )
        items.append(
            RamFeature(
                id=str(raw["id"]),
                rank=int(raw["rank"]),
                title=str(raw["title"]),
                grade=str(raw["grade"]),
                fx30_status=str(raw["fx30_status"]),
                risk=str(raw["risk"]),
                summary=str(raw["summary"]),
                why_ram_viable=str(raw["why_ram_viable"]),
                open_unknowns=str(raw["open_unknowns"]),
                nvram_revert_note=str(raw["nvram_revert_note"]),
                pids=pids,
                extra_byte_sites=sites,
                cpp_evidence=tuple(str(x) for x in raw.get("cpp_evidence", [])),
                search_terms=tuple(str(x) for x in raw.get("search_terms", [])),
            )
        )
    return sorted(items, key=lambda item: item.rank)


def load_non_ram_features(catalog_path: Path = NON_RAM_CATALOG_PATH) -> list[NonRamFeature]:
    doc = json.loads(catalog_path.read_text(encoding="utf-8"))
    return [
        NonRamFeature(
            id=str(raw["id"]),
            bucket=str(raw["bucket"]),
            title=str(raw["title"]),
            a6700_evidence=str(raw["a6700_evidence"]),
            fx30_comparison=str(raw["fx30_comparison"]),
            why_not_ram_flag=str(raw["why_not_ram_flag"]),
            alternative_path=str(raw["alternative_path"]),
        )
        for raw in doc.get("features", [])
    ]


def get_ram_feature(feature_id: str, catalog_path: Path = RAM_CATALOG_PATH) -> RamFeature:
    for item in load_ram_features(catalog_path):
        if item.id == feature_id:
            return item
    raise KeyError(f"Unknown RAM feature id: {feature_id}")
