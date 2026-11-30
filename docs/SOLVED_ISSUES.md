# a6700-dormant-lab — Solved Issues & Engineering Notes

A running log of technical blockers, binary-analysis pitfalls, and safety issues encountered and resolved while building the α6700 FW 2.00 dormant feature scanner and 1-by-1 test bench.

---

## Issue 1: `fwtool.py` `ext2.readExt2` Failed Extracting `appFw.so` from `nflasha15`

- **Symptom:** Running `DavidBuchanan314/fwtool.py`'s `ext2.readExt2()` against `0700_part_image/dev/nflasha15` inside decrypted α6700 FW 2.00 and FX30 FW 6.01 `fdat.bin` hung/exited abnormally without extracting `lib/appFw.so` (`89 MB`).
- **Root Cause:** `nflasha15` uses a 1024-byte ext2/ext4 block size. At 1024 B/block, an 89 MB file overflows direct, single-indirect, and double-indirect block pointers and requires **triple-indirect (`i_block[14]`)** block traversal.
- **Fix:** Implemented triple-indirect block walking in the offline extractor and verified extracted binaries against exact stock SHA-256 hashes:
  - α6700 FW 2.00 `appFw.so`: `89,027,992 B`, SHA-256 `e65fd595052be5d0e98ce8000dfcb94f90a2f8309de70ef140375052009b0ef3`
  - FX30 FW 6.01 `appFw.so`: `79,032,104 B`, SHA-256 `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883`

---

## Issue 2: `PT_LOAD[1]` Virtual Address vs File Offset Delta (`+0x10000`)

- **Symptom:** Hardcoding file offsets for menu permission bytes (e.g., `dynamic_active` leaf `0x3a3` gate at file offset `0x04b7b93a`, or Powerful6700 `app-4bd5eda` vs `a6700_features_spec.h` `0x04be5eda`) causes off-by-`0x10000` reads when converting between offline file inspection and runtime `g_load_base + elf_va`.
- **Root Cause:** In α6700 FW 2.00 `appFw.so`, `PT_LOAD[0]` has `p_vaddr == p_offset`, whereas `PT_LOAD[1]` (writable `.data` / menu tables) is page-aligned with a `+0x10000` virtual address delta (`elf_va = file_offset + 0x10000`).
- **Fix:** `src/dormant_lab/domain/elf_inspector.py` parses actual ELF64 `PT_LOAD` program headers (`parse_pt_load_segments` + `va_to_file_offset`) for every lookup so catalog entries store canonical ELF VAs (`0x04b8b93a` for `dynamic_active` leaf `0x3a3`) and both offline file checks and live RAM probes stay 100% consistent.

---

## Issue 3: Slow Offline Symbol Scanning (~115s Across 14 Features on 89 MB Binary)

- **Symptom:** Initial `test_all_ram_catalog_preimages_match_stock_appfw` test stalled for >100 seconds scanning `appFw.so`.
- **Root Cause:** Using `re.finditer(rb"(?:PRM_HAITA|PRM|BKID_APP)[A-Za-z0-9_]*" + esc + ..., raw, re.IGNORECASE)` caused catastrophic regex backtracking across all 89 MB on every `PRM`/`BKID_APP` prefix.
- **Fix:** Replaced regex scanning in `_scan_symbols()` with C-level `bytes.find()` + bounded ASCII identifier expansion (`[A-Za-z0-9_]`) and added optional `raw_cache` reuse for batch runs. Full 14-feature offline binary verification + entire test suite dropped from **>115s to 3.99s**.

---

## Issue 4: Community Confusion Over Shutter Angle, Native De-Squeeze & DCI 4K on α6700 FW 2.00

- **Symptom:** Unclear whether Native Shutter Angle, Native Anamorphic De-Squeeze, and XAVC S-I DCI 4K were hidden behind disabled PIDs in α6700 FW 2.00 (like Cine EI and Flexible Exposure) or absent altogether.
- **Root Cause (Confirmed via Binary Diff vs FX30 FW 6.01):**
  - **Shutter Angle:** `0 PRMs`, `0 BKIDs`, `0 sequences` in α6700 FW 2.00 (only 2 empty RTTI type stubs), vs 34 full symbols in FX30 FW 6.01 (`PRM_setting_shutter_angle`, `FUNC_shutter_angle_*`).
  - **Native Anamorphic De-Squeeze:** Only 1 extern stub (`BKID_APP_extern_de_squeeze_disp`) in α6700 FW 2.00, vs full `sequence_set_de_squeeze_disp::run()` in FX30 FW 6.01.
  - **XAVC S-I DCI 4K:** Only 1 extern stub (`BKID_APP_extern_dci_4k_rec_frame_rate`) in α6700 FW 2.00, vs 18 full `PRM_setting_*_xavc_s_i_dci_4k*` entries in FX30 FW 6.01.
- **Fix:** Explicitly separated all 13 non-flag-unlockable items into `non_ram_only/catalog.json` (`CP_OR_CUSTOM_CODE_REQUIRED` vs `HARDWARE_IMPOSSIBLE`) and gave them their own GUI tab so contributors focus RAM-only flag work on the 14 features that actually have compiled C++ implementations.

---

## Issue 5: Raw Discord Webhook Exposure Risk in a Public Repository

- **Symptom:** Placing a raw `https://discord.com/api/webhooks/<id>/<token>` URL directly inside a public GitHub repo allows automated GitHub scraper bots to spam or delete the webhook, while hosting an unauthenticated ingest endpoint directly on a personal VPS increases attack surface alongside unrelated production sites.
- **Fix:**
  - Switched telemetry transport (`src/dormant_lab/integrations/telemetry.py`) to Discord `multipart/form-data` (embed summary + full `.log` file attachment) with automatic webhook token masking in CMD output (`mask_webhook_url`) and username/path scrubbing (`scrub_sensitive_text`).
  - Added a zero-VPS Cloudflare Worker relay (`cloudflare_worker/worker.js`, live at `https://a6700-telemetry-relay.xeruslynx86.workers.dev`) that validates `POST` + `multipart/form-data` + `X-Dormant-Lab-Session` / `X-AlphaDeck-Session` + `<= 512 KB` and forwards to an encrypted Cloudflare Secret `DISCORD_WEBHOOK_URL`.

---

## Issue 6: High-Risk NVRAM Persistence Hazard on Pixel Shift (`0x04b5`)

- **Symptom:** Prior FX30 research (OlliV) hit boot-loops when writing raw BK4 backup property `0x02cf02ca` for Pixel Shift.
- **Fix:** Tagged `pixel_shift` as `risk: "HIGH"` in `ram_only/catalog.json`, wired a mandatory confirmation warning dialog in the GUI before RAM injection, and added explicit per-feature NVRAM revert warnings reminding testers to switch experimental modes back to `OFF` before powering off.
