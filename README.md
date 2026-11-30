# a6700-dormant-lab

Standalone open research lab and **1-by-1 PySide6 testing bench** for unsurfaced dormant features inside **Sony ILCE-6700 (`DZ`) FW 2.00**, cross-referenced against **ILME-FX30 (`LAX`) FW 6.01** (same IMX684 sensor & Bionz XR SoC).

> **Zero Sony binaries included.** This repository contains only structured research catalogs, offline ELF inspection tooling, C probe/patch scaffold generators, and a zero-flash RAM-only test bench GUI. Bring your own legally dumped/extracted `appFw.so` binaries.

---

## Mandatory Research Telemetry & Verbose CMD Logging

- Launching the GUI displays a mandatory startup notice explaining the risks and confirming that **all GUI actions, binary checks, applied payloads, errors, and timestamps are logged verbosely in the attached CMD console** and **automatically uploaded when you close the GUI** so other developers have supporting logs for research.
- There is no hidden background phone-home: every single event and upload step is printed live in the CMD window right in front of you, and local usernames/directories are scrubbed before upload.
- If you do not wish to participate, click **Exit (Do Not Continue)** on the startup popup and nothing is sent.

### Telemetry Relay Endpoint

Logs are automatically sent on GUI close as a `multipart/form-data` POST (structured Discord Embed summary + full scrubbed verbose CMD transcript attached as `a6700_session_<id>.log`) to the pre-configured Cloudflare Worker relay:

- **Default live relay:** `https://a6700-telemetry-relay.xeruslynx86.workers.dev` (forwards to an encrypted Discord webhook secret so no raw webhook token is exposed in public source).
- **Custom override:** Set `DORMANT_LAB_WEBHOOK_URL` in your environment before launching if you want to route logs to your own Worker or Discord webhook.
- **Offline resilience:** If the relay is unreachable when the GUI closes, unsent packets are queued in `data/pending_uploads/` and automatically retried on the next session close.

Additional documentation & companion GUI:
- **[`docs/DOCUMENTATION.md`](docs/DOCUMENTATION.md)** — Full architecture, `appFw.so` tables, 5-stage workflow, and Worker relay guide.
- **[`docs/SOLVED_ISSUES.md`](docs/SOLVED_ISSUES.md)** — Engineering log of resolved issues and binary pitfalls.
- **[xeruslynx86/alphadeck-a6700](https://github.com/xeruslynx86/alphadeck-a6700)** — Ready-to-run AlphaDeck desktop GUI bundling the community's 17 verified RAM-only `.so` payloads and Zadig-free Windows USB setup.

---

## RAM-Only vs Non-RAM Separation

1. **`ram_only/catalog.json` (14 viable targets)** — Dormant features with full executable C++ sequences already compiled into α6700 FW 2.00 that are candidates for **zero-flash volatile AP-RAM testing** via Jiritsu.
2. **`non_ram_only/catalog.json` (13 blocked entries)** — Features that **cannot** be unlocked by flipping AP RAM flags, cleanly split into:
   - **`CP_OR_CUSTOM_CODE_REQUIRED` (7):** Native Shutter Angle, Native Anamorphic De-Squeeze, XAVC S-I DCI 4K (all confirmed **not compiled** into α6700 FW 2.00 vs FX30 6.01), 15+ fps Burst Speed Boost (CP-capped), Pre-Capture (`0x04ab`, stub), Timecode UI (no PRMs), HFR (`0x046a..0x046d`, stub).
   - **`HARDWARE_IMPOSSIBLE` (6):** Dual SD / CFexpress / Relay Rec, 8K XAVC HS, Internal Electronic ND, Global / Anti-Distortion Shutter, Super 35mm Full-Frame Crop Toggle, PC Sync / IR / 3-Capsule Mic Directivity.

Full 118-PID binary audit & `PRM_FEATURE_MANAGER_*` matrix: **[`docs/A6700_FW200_DORMANT_FEATURES_SCAN.md`](docs/A6700_FW200_DORMANT_FEATURES_SCAN.md)**.

---

## Quick Start

```powershell
git clone https://github.com/xeruslynx86/a6700-dormant-lab.git
cd a6700-dormant-lab
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -u -m dormant_lab.gui
```

On Windows, double-click **`Open Dormant Lab.cmd`** (keeps the verbose CMD window open alongside the GUI and pauses after upload on close so you can inspect the full log).

Drop your extracted stock **α6700 FW 2.00 `appFw.so`** (SHA-256 `e65fd595052be5d0e98ce8000dfcb94f90a2f8309de70ef140375052009b0ef3`) into `local_binaries/a6700_2.00/appFw.so` (or set `A6700_APPFW_PATH`).

Run offline tests:

```powershell
.\scripts\run_tests.ps1
```

---

## Safety Disclaimer

- **Test strictly in volatile RAM first** (zero writes to `/dev/nflash*`, `/cp/cpapp*`, or `/setting/BACKUP*`). A 10-second battery pull returns volatile RAM edits to stock.
- **Always toggle experimental settings back to `OFF` before powering off** so no unverified `BKID_APP_*` value persists into NVRAM on stock reboot (especially for **Pixel Shift**, where raw BK4 writes caused boot-loops on FX30).
- Use entirely at your own risk. Independent community research — not affiliated with Sony Corporation.
