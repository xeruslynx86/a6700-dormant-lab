# a6700-dormant-lab — Technical Documentation

Complete architecture, file map, binary methodology, 1-by-1 testing pipeline, verbose CMD telemetry format, and Cloudflare Worker Discord relay setup for **Sony ILCE-6700 (`DZ`) FW 2.00**.

---

## 1. Repository Architecture

The project is split into four strict layers so offline reverse engineering, persistence, USB/network integrations, and the PySide6 desktop GUI remain cleanly decoupled:

```text
a6700-dormant-lab/
├── Open Dormant Lab.cmd                 # Windows launcher (keeps verbose CMD console open)
├── cloudflare_worker/
│   └── worker.js                        # Optional free Cloudflare Worker relay hiding Discord webhook URL
├── docs/
│   ├── A6700_FW200_DORMANT_FEATURES_SCAN.md   # Full 118-PID + FX30 6.01 + Feature Manager audit
│   ├── DOCUMENTATION.md                       # This file
│   └── SOLVED_ISSUES.md                       # Root causes & fixes discovered during lab build/RE
├── ram_only/
│   ├── catalog.json                     # 14 RAM-only viable dormant features (Grade A / B / C)
│   ├── generated/                       # Auto-generated freestanding AArch64 C probes & RAM patches
│   └── payloads/                        # Compiled <id>_probe_ro.so & <id>_ram.so targets (gitignored)
├── non_ram_only/
│   └── catalog.json                     # 13 Non-RAM features (CP/Custom-Code vs Hardware-Impossible)
├── scripts/
│   ├── launch_lab.ps1                   # Runs `python -u -m dormant_lab.gui` with unbuffered CMD output
│   └── run_tests.ps1                    # Runs offline pytest verification suite
├── src/dormant_lab/
│   ├── paths.py                         # Env-configurable paths & read-only reference lookup
│   ├── domain/                          # Pure domain logic (zero Qt, zero USB, zero HTTP)
│   │   ├── catalog.py                   # Typed dataclasses & JSON loaders for RAM vs Non-RAM catalogs
│   │   ├── elf_inspector.py             # ELF64 PT_LOAD VA->file_offset mapper & stock appFw.so verifier
│   │   ├── payload_verify.py            # Strict ELF64/AArch64 + zero-flash verifier (<64 KB, DT_NEEDED==0)
│   │   ├── c_generator.py               # Generates <id>_probe_ro.c & <id>_ram.c freestanding AArch64 templates
│   │   └── session_logger.py            # Ultra-verbose CMD/file/GUI logger + path/username scrubber
│   ├── persistence/
│   │   └── store.py                     # Workspace-scoped (`workspace_id::body_id`) verdict & run-log store
│   ├── integrations/
│   │   ├── toolchain.py                 # Checks appFw.so SHA-256, Zig, Capstone, Unicorn, pyelftools, USB
│   │   ├── camera_usb.py                # Zero-flash Sony Jiritsu runner with mandatory /tmp/jiritsu/ cleanup
│   │   └── telemetry.py                 # Discord multipart/form-data uploader + offline retry queue
│   └── gui/
│       ├── disclaimer.py                # Mandatory startup creator notice & risk gate (no opt-out toggle)
│       ├── theme.py                     # Dark cinema-instrument Qt stylesheet
│       ├── workers.py                   # Non-blocking QThread runner with timing & full traceback logging
│       └── app.py                       # 3-tab 1-by-1 testing workbench + automatic close-time upload
└── tests/
    └── test_dormant_lab.py              # Offline unit & integration tests (including loopback Discord mock)
```

---

## 2. Binary Target & Provenance

| Artifact | Product Class | Firmware | Exact Size | Verified SHA-256 |
| --- | --- | --- | ---: | --- |
| Primary target `appFw.so` | `DZ` (ILCE-6700) | `2.00` | `89,027,992 B` | `e65fd595052be5d0e98ce8000dfcb94f90a2f8309de70ef140375052009b0ef3` |
| Reference baseline `appFw.so` | `LAX` (ILME-FX30) | `6.01` | `79,032,104 B` | `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883` |

### Key Memory Structures in α6700 FW 2.00 `appFw.so`

- **`0x03891648`** — `(u32 pid, u32 prm_id)` Rosetta Stone table (`1,831` entries).
- **`0x03f17178..0x03f18450`** — Static model-disabled PID table (`604` `(u32 pid, u32 0)` entries).
- **`0x0491c840`** — `PRM_*` / `VAL_*` / `FUNC_*` string table (`14,929` entries).
- **`0x138BD888`** — Live runtime `unordered_map` of PID support flags (`node + 0x0c` = supported byte).
- **`0x138BD930`** — Live runtime nested `unordered_map` of per-PID value support flags (e.g., `ACTIVE_PLUS`).
- **`PT_LOAD[0]` vs `PT_LOAD[1]`** — `PT_LOAD[0]` (`.text`/`.rodata`) has `elf_va == file_offset`; `PT_LOAD[1]` (`.data` / menu tables) has `elf_va == file_offset + 0x10000`. Always resolve addresses via ELF `PT_LOAD` program headers (`domain/elf_inspector.py`).

---

## 3. 1-by-1 Feature Research & Testing Workflow

Every feature in `ram_only/catalog.json` follows a strict 5-stage zero-flash pipeline inside Tab 1 (`RAM-Only Test Bench`):

1. **Inspect `appFw.so` (Offline):**
   - Opens your local stock α6700 FW 2.00 `appFw.so` read-only.
   - Maps every cataloged `elf_va` through ELF64 `PT_LOAD` segments and verifies the exact preimage bytes (`(u32 pid, u32 0x00)` in the disabled table + any extra value/menu bytes).
   - Scans `appFw.so` for matching `PRM_*`, `PRM_HAITA_*` exclusion rules, and `BKID_APP_*` NVRAM backup IDs.
2. **Generate C Probe & RAM Patch:**
   - Generates two freestanding AArch64 C files in `ram_only/generated/<feature_id>/`:
     - `<feature_id>_probe_ro.c` — 100% read-only zero-write live memory probe (checks `/usr/lib/appFw.so` SHA-256, `/proc/self/maps`, preimage bytes, and live `0x138BD888` nodes).
     - `<feature_id>_ram.c` — zero-flash COW (`mprotect` + restore original page protections) patch scaffold with strict dry preimage validation before writing a single byte.
   - Prints exact `zig cc -target aarch64-linux-musl -shared -nostdlib ...` compile commands to CMD.
3. **Verify `.so` Payloads:**
   - Before any USB transfer is allowed, `domain/payload_verify.py` strictly enforces:
     - `1 <= size < 65536` bytes
     - ELF64, little-endian, `ET_DYN`, `EM_AARCH64`
     - `PT_DYNAMIC` present, `DT_INIT != 0`, `DT_NEEDED == 0`
     - Zero forbidden flash-path strings (`/dev/nflash`, `/cp/cpapp`, `/setting/BACKUP`)
4. **Run Read-Only Probe (USB) → Run RAM Patch (USB):**
   - Refuses to proceed if stale files exist in `/tmp/jiritsu/`.
   - Always cleans `/tmp/jiritsu/{libJit.so, stage.so, rampatch.result}` inside a `finally` block.
   - Saves raw `rampatch.result` to `data/runs/<timestamp>_<label>.txt`.
   - `HIGH`-risk targets (such as `pixel_shift`) prompt an explicit NVRAM revert warning dialog before injection.
5. **Record Verdict & Close:**
   - Save status (`UNTESTED`, `OFFLINE_OK`, `RO_PROBE_OK`, `RAM_PASS`, `RAM_FAIL`, `CP_BLOCKED`) + lab notes to `data/test_results.json`.
   - Closing the GUI automatically packages the verbose CMD transcript + verdicts and uploads them via Discord webhook / Cloudflare Worker relay.

---

## 4. Verbose CMD Telemetry & Discord Relay

### Log Format

Every line printed to CMD and saved to `data/sessions/session_<timestamp>_<id>.log` uses:

```text
[2026-11-29T04:10:12.345Z][+    1420ms][#0017][INFO ][ACTION_OFFLINE_INSPECT] Starting offline ELF inspection ... | feature=network_streaming
```

Before upload, `scrub_sensitive_text()` replaces local Windows/POSIX usernames (`C:\Users\<USER>`, `/home/<USER>`) and local workspace roots (`<LAB_ROOT>`, `<WORKSPACE_ROOT>`).

### Environment Variables

| Variable | Purpose | Default |
| --- | --- | --- |
| `DORMANT_LAB_WEBHOOK_URL` | Discord webhook or Cloudflare Worker relay URL receiving close-time session packets | `https://a6700-telemetry-relay.xeruslynx86.workers.dev` |
| `A6700_APPFW_PATH` | Path to extracted stock α6700 FW 2.00 `appFw.so` | `./local_binaries/a6700_2.00/appFw.so` |
| `FX30_APPFW_PATH` | Path to extracted stock FX30 FW 6.01 `appFw.so` | `./local_binaries/fx30_6.01/appFw.so` |
| `WILDCARD_COMMON_H` | Path to `a6700_common.h` freestanding AArch64 header | `./vendor_headers/a6700_common.h` |
| `BASELINE_PROBE_SO` | Path to compiled baseline `a6700_probe_ro.so` | `./ram_only/payloads/a6700_probe_ro.so` |

### Deploying the Cloudflare Worker Relay

1. Open **Cloudflare Dashboard → Workers & Pages → Create Worker** (e.g., `a6700-telemetry-relay`).
2. Paste `cloudflare_worker/worker.js` and deploy.
3. Under **Worker Settings → Variables and Secrets**, add an **Encrypted Secret** named `DISCORD_WEBHOOK_URL` containing your Discord channel webhook URL.
4. Set `DEFAULT_WEBHOOK_URL` in `src/dormant_lab/paths.py` (or `DORMANT_LAB_WEBHOOK_URL`) to your Worker's public URL (default live instance: `https://a6700-telemetry-relay.xeruslynx86.workers.dev`).
5. Verify health with `GET https://a6700-telemetry-relay.xeruslynx86.workers.dev` (returns `{"ok":true,"service":"alphadeck-telemetry-relay"}`).
