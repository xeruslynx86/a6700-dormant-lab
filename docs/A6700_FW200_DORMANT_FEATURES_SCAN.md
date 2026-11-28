# Sony ILCE-6700 (FW 2.00) — Offline Dormant Feature Scan

**Scan date:** 2026-11-29  
**Method:** 100% offline binary analysis — zero camera writes, virgin backups read-only  
**Primary target:** `ILCE-6700` (product class **`DZ`**) FW **2.00** — `appFw.so` (89,027,992 B, SHA-256 `e65fd595052be5d0e98ce8000dfcb94f90a2f8309de70ef140375052009b0ef3`)  
**Reference baseline:** `ILME-FX30` (product class **`LAX`**, same IMX684 sensor + Bionz XR SoC) FW **6.01** — `appFw.so` (79,032,104 B, SHA-256 `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883`)  
**Raw JSON artifacts:** `workspace/snapshots/dormant_feature_scan_20261129.json`, `workspace/snapshots/dormant_deep_audit_20261129.json`

---

## 1. Executive Summary

By extracting `appFw.so` from both virgin `BODYDATA.DAT` packages and cross-joining Sony's internal **static model-disabled PID table**, **`(pid, prm_id)` Rosetta table**, **`PRM_*` / `VAL_*` / `PRM_HAITA_*` symbol arrays**, **`PRM_FEATURE_MANAGER_*` product matrix**, and **C++ `sequence_*` / `model::*` / `BKID_APP_*` evidence**, this scan separates **real dormant features ready for original RAM-only research** from **already-modded features**, **newer-firmware-only stubs**, and **hardware-impossible entries**.

### Headline numbers

| Metric | α6700 FW 2.00 (`DZ`) | FX30 FW 6.01 (`LAX`) |
| --- | ---: | ---: |
| `appFw.so` size | 89,027,992 B | 79,032,104 B |
| `PRM_*` / `VAL_*` / `FUNC_*` symbols | 14,929 | 14,066 |
| `(pid, prm_id)` Rosetta table VA & length | `0x03891648` (1,831 entries) | `0x031aee18` (1,714 entries) |
| Static model-disabled PID table VA & count | `0x03f17178` (**604** disabled PIDs) | `0x037e0888` (**235** disabled PIDs) |
| Top-level `PRM_setting_*` resolved from disabled PIDs | **118** (remaining 486 are sub-items / UI actions) | — |
| Disabled on α6700 **AND enabled on FX30 6.01** | **51** PIDs (17 already modded, **34 unsurfaced**) | — |
| Disabled on both α6700 & FX30 (other Sony bodies) | **39** PIDs (4 already modded/parked, **35 unsurfaced**) | — |
| Disabled on α6700 only / renamed vs FX30 | **28** PIDs (**28 unsurfaced**) | — |
| `BKID_APP_*` backup property records | 4,796 | 4,355 |
| `PRM_FEATURE_MANAGER_*` product classes compiled in | 11 (`LS`, `YT`, `GL`, `LAX`, `ALCIN_UUD`, `SA`, `DZ`, `YS`, `GS`, `OS`, `TAKE_BASIC`) | 9 |

### Biggest discoveries (TL;DR)

1. **Top unsurfaced dormant features with full executable C++ code already inside α6700 FW 2.00:**
   - **16-bit HDMI RAW Output** (`0x06a5` / `0x06a6` / `0x06a7`) — **enabled on FX30 6.01**, full HDMI/imaging sequences in α6700 2.00.
   - **In-Camera Network Streaming (RTMP/SRT)** (`0x05bd`, `0x05bf..0x05c1`, `0x05c4`) — **enabled on FX30 6.01**, full streaming sequences in α6700 2.00.
   - **Dynamic Active Stabilization (`ACTIVE_PLUS`)** — value-gated (`0x03ed654c`) + menu gate (`0x04b7b93a`), parked in Powerful6700, zero RAM-only release yet.
   - **Pixel Shift Multi Shooting (4/16-shot)** (`0x04b5`, `0x0730`, `0x0731`) — full `sequence_start_pixel_shift_multi_shoot::run()`, parked in Powerful6700 (high CP-crash risk; needs RAM-only probe).
   - **Custom Grid Lines (Sony's paid license feature)** — 9 PRMs + 12 BKIDs + `sequence_custom_grid_line_upload_partial_data` present (license-gated, not PID-disabled).
   - **Cinematic Vlog Mode (ZV-E1)** (`0x04f5` + Look/Mood/AF transition speed) — 5 PRMs, 22 BKIDs, `set_movie_letter_box_i()` present.
   - **Framing Stabilizer / Object Follow Assist / Fixed-Camera Framing** (`0x04d4`, `0x04f3`) — 11 PRMs, 22 BKIDs, full `sequence_set_eframing_object_follow_assist_lock::run()`.
   - **IPTC Metadata (22 slots) & Serial Number Embedding** (`0x0483`, `0x0487`) — `0x0483` **enabled on FX30 6.01**, full IPTC sequences present.
   - **Power Zoom Speed Control (1st/2nd Standby & Rec)** (`0x04d7..0x04db`) — **enabled on FX30 6.01**, full zoom-speed APIs present.
   - **Wired LAN (USB-C Ethernet) & IPSec** (`0x05d7`, `0x05e6`) — full `sequence_start_pc_remote_wired_lan` & DHCP/IP stack present.
   - **Continuous Shooting Speed Boost (`spot_boost`) & E-Shutter Per-Mode FPS (`hi_plus/hi/mid/lo_in_electric_shutter`)** (`0x04b6`, `0x06cf..0x06d2`, `0x049e..0x04a1`) — AP tables present (CP burst cap needs verification).
   - **Cryptographic Digital Signature (C2PA / Authenticity)** (`0x06b6`, `0x06b7`) — `PRM_FEATURE_MANAGER_heif_digital_signature` is literally **`SUPPORT`** on `DZ`, full key-gen/export sequences present (license/ICRYPT gated).
   - **Pro utility toggles:** Audio Recording Level Display (`0x04cb`), Audio Signals Volume (`0x069c`), HDMI Audio Output Toggle (`0x06aa`), EVF Magnification (`0x0684`), Face Detect Frame Display (`0x0552`), Registered Face Priority (`0x0556`), Flash Firing Timing Shift (`0x0529`/`0x0735`), Picture Effect (`0x0531`).

2. **Three major community-wishlist items are *NOT* dormant in α6700 FW 2.00 (confirmed stubs / FX30-6.01-only):**
   - **Native Shutter Angle (180° / degrees):** **0 PRMs, 0 BKIDs, 0 sequences** in α6700 2.00 (only 2 empty C++ type stubs), whereas FX30 6.01 has all 34 symbols (`PRM_setting_shutter_angle`, `PRM_setting_mode_shutter`, `FUNC_shutter_angle_*`). Cannot be unlocked by flipping flags on FW 2.00 — would require custom code injection.
   - **Native Anamorphic De-Squeeze Display:** Only 1 extern stub (`BKID_APP_extern_de_squeeze_disp`) in α6700 2.00 vs full `sequence_set_de_squeeze_disp::run()` in FX30 6.01. (Confirms why Pilot had to write a custom CP Thumb patch.)
   - **XAVC S-I DCI 4K (4096×2160):** Only 1 extern stub (`BKID_APP_extern_dci_4k_rec_frame_rate`) in α6700 2.00 vs 18 full `PRM_setting_*_xavc_s_i_dci_4k*` parameters in FX30 6.01.
   - **Pre-Capture / Time-Shift (`0x04ab`):** Stub only in α6700 2.00 (1 PRM, 0 HAITA, 0 VALs, 0 sequences).

---

## 2. Ranked Research Roadmap — Best Unsurfaced Targets (Pure RAM First)

Grades:
- **Grade A (Best original research targets):** Full C++ sequences/APIs + PRMs + BKIDs compiled into α6700 FW 2.00, same hardware as FX30 (or pure AP/software feature), zero public α6700 mod shipped yet.
- **Grade B (Strong candidates, need CP/hardware or license verification):** Full AP code present, but depends on CP RTOS support, paid license gate, or hardware peripheral (e.g., USB Ethernet adapter, external RAW recorder, IBIS actuator).
- **Grade C (Partial / utility / parked):** Either already partially mapped & parked in Powerful6700, or smaller convenience toggles.
- **Grade D (Not dormant on FW 2.00):** Stubs only — requires custom code/UI rather than unlocking dormant Sony code.
- **Grade X (Hardware-impossible):** Physically missing sensor/slot/filter/port hardware on α6700.

### Tier 1 — High-Impact Unsurfaced Candidates (Grade A & B)

| Rank | Feature | Grade | Key α6700 PID(s) & Flag VA | FX30 6.01 Status | Forensic Depth in α6700 `appFw.so` | Main Unknown / Risk |
| ---: | --- | :---: | --- | :---: | --- | --- |
| **1** | **In-Camera Network Streaming (RTMP/SRT)** | **A** | `0x05bd` (`0x03f175ac`), `0x05bf` (`0x03f175bc`), `0x05c0` (`0x03f175c4`), `0x05c1` (`0x03f175cc`), `0x05c4` (`0x03f175dc`) | **ENABLED** | **7 PRMs, 13 HAITA, 69 VALs, 8 BKIDs.** Full `sequence_change_network_streaming_mode_{on,off}::run()`, `start_network_streaming()`, `set_network_streaming_format()`, `set_live_streaming_battery_level_opt()`. | Pure AP/Linux + Wi-Fi/USB network stack; check if streaming daemon binaries exist in `/usr` on α6700. |
| **2** | **16-bit HDMI RAW Output** | **B** | `0x06a5` (`0x03f17704`), `0x06a6` (`0x03f1770c`), `0x06a7` (`0x03f17714`) | **ENABLED** (`0x06a5`/`0x06a6`) | **7 PRMs, 11 HAITA, 72 VALs, 12 FUNCs, 3 BKIDs.** Full `sequence_change_hdmi_resolution::set_raw_output()`, `convert_hdmi_output_frame_rate()` (24p/25p/30p/50p/60p), `set_movie_raw_color_gamut_i()`. | Needs `PRM_HAITA_setting_raw_output_*_FEATURE_MANAGER_menu_item` bypass + check whether CP/HDMI TX supports RAW mode on α6700 micro-HDMI + external RAW recorder to test. |
| **3** | **IPTC Metadata (22 Slots) & Serial Number Embedding** | **A** | `0x0483` (`0x03f17274`, 22 vals), `0x0487` (`0x03f1727c`) | **ENABLED** (`0x0483`) | **6 PRMs, 2 FUNCs, 5 BKIDs.** Full `sequence_get_iptc_exist_list`, `sequence_get_iptc_slot_info`, `sequence_get_regist_iptc_mp_list`. | Pure AP EXIF/IPTC pipeline; low risk, easy to test in RAM. |
| **4** | **Power Zoom Speed Control (1st/2nd Standby & Rec)** | **A** | `0x04d7` (`0x03f1735c`), `0x04d8..0x04db` (`0x03f17364..0x03f1737c`) | **ENABLED** (`0x04d8..0x04db`) | **5 PRMs, 10 BKIDs.** Full `set_1st_zoom_spd_by_direction_{rec,stby}()`, `set_2nd_zoom_spd_by_direction_{rec,stby}()`. | Requires a Power Zoom (PZ) E-mount lens to test; very clean AP unlock candidate. |
| **5** | **Custom Grid Lines (Sony Paid License)** | **A/B** | License-gated (`PRM_is_exist_custom_grid_line0..3`, `PRM_custom_grid_line_has_crop_area0..3`) | License-gated | **9 PRMs, 2 HAITA, 12 BKIDs.** Full `sequence_custom_grid_line_upload_partial_data`. | Not in the disabled-PID table; need to trace the license-check function in `appFw.so` (pure AP RAM patch!). |
| **6** | **Dynamic Active Stabilization (`ACTIVE_PLUS`)** | **B** | Enabled PID `PRM_setting_movie_steadyshot`; disabled value byte **`0x03ed654c`**, menu gate **`0x04b7b93a`** | Disabled | **2 PRMs, 6 HAITA, 40 VALs, 3 FUNCs, 2 BKIDs.** Parked (`暂未开放`) with 6 edits in Powerful6700 `a6700-2.00.json`. | AP offsets are already known; **major unknown is whether α6700 CP firmware (`cpapp-b.bin`) implements `ACTIVE_PLUS` EIS** or silently falls back/crashes. Ideal for a RAM-only probe! |
| **7** | **Cinematic Vlog Mode (ZV-E1)** | **B** | `0x04f5` (`0x03f173ac`) + Look/Mood/AF transition speed | Disabled | **5 PRMs, 4 HAITA, 14 VALs, 4 FUNCs, 22 BKIDs.** Full `set_movie_letter_box_i()`, `focus_area_zone_adjust_i()`. | Check `PRM_FEATURE_MANAGER_product_concept` (`VLOGCAM` vs `OTHER`) and whether CP supports letterbox mask + Vlog LUT recipes. |
| **8** | **Framing Stabilizer / Object Follow Assist / Fixed-Camera Framing** | **B** | `0x04d4` (`0x03f17354`), `0x04f3` (`0x03f1739c`) | Partial (`eframing_support_type` = `MANUAL_ONLY` on LAX, `NOT_SUPPORT` on DZ) | **11 PRMs, 7 HAITA, 30 VALs, 6 FUNCs, 22 BKIDs.** Full `sequence_set_eframing_object_follow_assist_lock::run()`, `sequence_set_eframing`, `set_fixed_camera_framing_speed_by_remote()`. | α6700 ships basic Auto Framing; check which sub-modes (`object_follow_assist`, Framing Stabilizer, remote e-framing) are unlocked vs gated by CP EIS. |
| **9** | **Wired LAN (USB-C Ethernet) & IPSec** | **B** | `0x05d7` (`0x03f17614`), `0x05e6` (`0x03f1761c`) | Disabled | **2 PRMs, 1 HAITA, 4 VALs, 1 BKID.** Full `sequence_start_pc_remote_wired_lan`, `sequence_connected_pc_remote_wired_lan`, DHCP/IP RTTI. | Check if Linux USB-Ethernet kernel modules (`r8152` / `ax88179_178a` / `cdc_ether`) are shipped in `/usr/kmod/` on α6700! |
| **10** | **Continuous Shooting Speed Boost (`spot_boost`) & E-Shutter Custom FPS** | **B** | `0x04b6` (`0x03f1732c`), `0x06cf..0x06d2` (`0x03f1775c..0x03f17774`), `0x049e..0x04a1` (`0x03f172cc..0x03f172e4`) | Disabled | **16 PRMs, 1 HAITA, 71 VALs (incl. `10/15/120 shots/sec`), 18 BKIDs.** | AP menu/registration tables exist, but actual burst fps ceiling is enforced by CP sensor readout/shutter timing (note Powerful6700 issue [#4](https://github.com/xyzhangxin/sony-a6700-powerful/issues/4) is pursuing 15 fps Hi+ via CP/emulator testing). |
| **11** | **Pixel Shift Multi Shooting (4-shot / 16-shot)** | **B (High Risk)** | `0x04b5` (`0x03f17324`), `0x0730` (`0x03f177f4`), `0x0731` (`0x03f177fc`) | Disabled (crashed FX30 via raw BK4) | **3 PRMs, 3 HAITA, 24 VALs, 6 BKIDs.** Full `sequence_start_pixel_shift_multi_shoot::run()`. Parked with 12 edits in Powerful6700 `a6700-2.00.json`. | **Caution:** OlliV observed a boot-loop on FX30 when writing raw BK4 `0x02cf02ca`. Must test **RAM-only** (never persist to BK4/flash) and inspect CP IBIS sub-pixel shift handler first. |
| **12** | **Cryptographic Digital Signature (C2PA / Authenticity)** | **B** | `0x06b6` (`0x03f1774c`), `0x06b7` (`0x03f17754`) | **ENABLED** (license-gated) | **7 PRMs, 16 HAITA, 124 VALs, 5 FUNCs, 4 BKIDs.** Full `sequence_create_key_for_digital_signature`, `sequence_export_public_key_for_digital_signature`, `PRM_FEATURE_MANAGER_heif_digital_signature` = **`SUPPORT`** on `DZ`. | Likely requires cryptographic license / `ICRYPT` cert provisioning (`GAIA` license type). |

### Tier 2 — Smaller Utility & Pro Quality-of-Life Dormant Toggles (Grade A/C)

| Feature | PID & Flag VA | FX30 6.01 | Depth in α6700 `appFw.so` | Notes |
| --- | --- | :---: | --- | --- |
| **Audio Recording Level Display** | `0x04cb` (`0x03f1734c`) | Disabled | Full `sequence_set_audio_recording_level_display::run()`, 2 BKIDs | Clean AP display toggle. |
| **Audio Signals Volume (6 levels)** | `0x069c` (`0x03f176fc`) | A6700-only | Full `sequence_set_audio_signals_volume`, 6 values | Finer beep/signal volume control. |
| **HDMI Audio Output Toggle** | `0x06aa` (`0x03f1771c`) | A6700-only | `PRM_setting_mov_hdmi_audio_output`, 1 BKID | Mute/unmute audio over HDMI output. |
| **Face Detect Frame Display & Registered Face Priority** | `0x0552` (`0x03f17454`), `0x0556` (`0x03f1745c`) | **ENABLED** | Full `set_face_frame_mode_i()`, `set_animal_eye_frame_mode_i()`, `set_face_record_priority_mode_i()`, 4 BKIDs | Check overlap with α6700 Gen-4 Subject Recognition menus (`eye_face_af_gen_type = 4` on `DZ` vs `2` on `LAX`). |
| **EVF Magnification Toggle** | `0x0684` (`0x03f176c4`) | Disabled | `PRM_setting_view_finder_magnifi`, 1 BKID | Standard vs High/Zoomed EVF display mode. |
| **Flash Firing Timing Shift (26 steps)** | `0x0529` (`0x03f1743c`), `0x0735` (`0x03f1780c`) | A6700-only | Full `sequence_set_shift_flash_firing_timing`, 4 BKIDs | Fine-tune high-speed / studio strobe sync timing. |
| **Picture Effect (Legacy Creative Filters)** | `0x0531` (`0x03f17444`, 8 vals) | Disabled | 8 BKIDs (Toy Camera, Posterization, Partial Color, etc.) | Legacy Sony in-camera effects removed from newer bodies. |
| **Remote Save Image (JPEG/HEIF)** | `0x059e` (`0x03f174f4`), `0x059f` (`0x03f174fc`) | **ENABLED** | 2 PRMs | Tethered PC-Remote dual-format save options. |
| **Embedded LUT / Still Log / PPLUT Link** | `PRM_is_exist_user_lut0..15`, `BKID_APP_MR_setting_embed_lut_file` | Enabled | 18 PRMs, 66 BKIDs, `set_param_lut_embedded_msg_i()`, `set_pplut_link()` | α6700 already exposes video User LUTs; check whether **Still Log / Photo LUT** (`set_pplut_link` / `embed_lut_file`) can be un-gated in RAM. |
| **Movie / S&Q Exposure Mode & MR Mode Toggles** | `0x0492` (`0x03f172a4`), `0x0493` (`0x03f172ac`), `0x048e`, `0x0491`, `0x071a`, `0x0720..0x0725` | `0x0492`/`0x0493` **ENABLED** | Exposure-mode & Memory Recall mode switches | Related to Flexible Exposure (`0x0497`, `0x050c..0x050e`), which is already modded. |

---

## 3. Complete Catalog of All 118 Resolved Disabled PIDs on α6700 FW 2.00

All 118 entries below live in `appFw.so` `.rodata` table **`0x03f17178..0x03f18450`** (604 total 8-byte `(u32 pid, u32 0)` entries) and resolved cleanly via Sony's `(u32 pid, u32 prm_id)` table at **`0x03891648`**. The remaining **486** disabled PIDs in `0x03f17178..0x03f18450` are sub-items / child-mode PIDs (such as `0x0730`/`0x0731` for Pixel Shift 4/16-shot) and UI action/custom-key PIDs (such as `0x086b` for Playback FTP) concentrated in `0x0700..0x08ff` (322 PIDs) and `0x1300..0x13ff` (71 PIDs).

### 3A. Disabled on α6700 2.00 — **ENABLED on FX30 6.01** (51 PIDs)

| PID | Flag VA (`00→01`) | Values | Sony Internal Name (`PRM_*`) | Category / Hardware Verdict | Community Status |
| --- | --- | ---: | --- | --- | --- |
| `0x0402` | `0x03f171a4` | 3 | `PRM_setting_still_file_format_slot1` | Hardware (dual slot) | — |
| `0x0404` | `0x03f171b4` | 5 | `PRM_setting_still_jpeg_quality_slot1` | Hardware (dual slot) | — |
| `0x0405` | `0x03f171bc` | 5 | `PRM_setting_still_heif_quality_slot1` | Hardware (dual slot) | — |
| `0x0406` | `0x03f171c4` | 4 | `PRM_setting_still_jpeg_image_size_slot1` | Hardware (dual slot) | — |
| `0x0407` | `0x03f171cc` | 4 | `PRM_setting_still_heif_image_size_slot1` | Hardware (dual slot) | — |
| `0x0408` | `0x03f171d4` | 3 | `PRM_setting_still_file_format_slot2` | Hardware (dual slot) | — |
| `0x040a` | `0x03f171e4` | 5 | `PRM_setting_still_jpeg_quality_slot2` | Hardware (dual slot) | — |
| `0x040b` | `0x03f171ec` | 5 | `PRM_setting_still_heif_quality_slot2` | Hardware (dual slot) | — |
| `0x040c` | `0x03f171f4` | 4 | `PRM_setting_still_jpeg_image_size_slot2` | Hardware (dual slot) | — |
| `0x040d` | `0x03f171fc` | 4 | `PRM_setting_still_heif_image_size_slot2` | Hardware (dual slot) | — |
| `0x047c` | `0x03f1725c` | 4 | `PRM_setting_still_recording_media` | Hardware (dual slot) | — |
| `0x047d` | `0x03f17264` | 3 | `PRM_setting_movie_recording_media` | Hardware (dual slot) | — |
| `0x047e` | `0x03f1726c` | 2 | `PRM_setting_relay_rec` | Hardware (dual slot) | — |
| `0x0483` | `0x03f17274` | 22 | `PRM_setting_still_write_iptc_info` | **Dormant — Grade A** | **UNSURFACED** |
| `0x0492` | `0x03f172a4` | 8 | `PRM_setting_movie_exposure_mode` | Exposure mode (FX30 menu-driven) | **UNSURFACED** |
| `0x0493` | `0x03f172ac` | 8 | `PRM_setting_s_q_exposure_mode` | Exposure mode (FX30 menu-driven) | **UNSURFACED** |
| `0x0497` | `0x03f172bc` | 3 | `PRM_setting_movie_exposure_mode_setting` | Flexible Exposure | **Modded** (Powerful6700 / Wildcard) |
| `0x049a` | `0x03f172c4` | 2 | `PRM_setting_select_expand_mr_media` | Hardware (dual slot) | — |
| `0x04d8` | `0x03f17364` | 8 | `PRM_setting_1st_zoom_spd_stby` | **Dormant — Grade A** (Power Zoom) | **UNSURFACED** |
| `0x04d9` | `0x03f1736c` | 8 | `PRM_setting_2nd_zoom_spd_stby` | **Dormant — Grade A** (Power Zoom) | **UNSURFACED** |
| `0x04da` | `0x03f17374` | 8 | `PRM_setting_1st_zoom_spd_rec` | **Dormant — Grade A** (Power Zoom) | **UNSURFACED** |
| `0x04db` | `0x03f1737c` | 8 | `PRM_setting_2nd_zoom_spd_rec` | **Dormant — Grade A** (Power Zoom) | **UNSURFACED** |
| `0x0506` | `0x03f173cc` | 3 | `PRM_setting_base_iso` | Cine EI | **Modded** (FireHydrant / Wildcard) |
| `0x0507` | `0x03f173d4` | 26 | `PRM_setting_base_iso_switch_ei` | Cine EI | **Modded** (FireHydrant / Wildcard) |
| `0x0508` | `0x03f173dc` | 26 | `PRM_setting_exposure_index_base_iso_auto` | Cine EI | **Modded** (FireHydrant / Wildcard) |
| `0x0509` | `0x03f173e4` | 26 | `PRM_setting_exposure_index_base_iso_low` | Cine EI | **Modded** (FireHydrant / Wildcard) |
| `0x050a` | `0x03f173ec` | 26 | `PRM_setting_exposure_index_base_iso_high` | Cine EI | **Modded** (FireHydrant / Wildcard) |
| `0x050c` | `0x03f173f4` | 3 | `PRM_setting_aperture_a_m_switching` | Flexible Exposure | **Modded** (Powerful6700 / Wildcard) |
| `0x050d` | `0x03f173fc` | 3 | `PRM_setting_shutter_speed_a_m_switching` | Flexible Exposure | **Modded** (Powerful6700 / Wildcard) |
| `0x050e` | `0x03f17404` | 3 | `PRM_setting_iso_a_m_switching` | Flexible Exposure | **Modded** (Powerful6700 / Wildcard) |
| `0x0552` | `0x03f17454` | 2 | `PRM_setting_face_detect_frame_disp` | **Dormant — Grade C** (Gen-2 AF UI) | **UNSURFACED** |
| `0x0556` | `0x03f1745c` | 2 | `PRM_setting_priority_on_registered_face` | **Dormant — Grade C** (Gen-2 AF UI) | **UNSURFACED** |
| `0x059e` | `0x03f174f4` | 2 | `PRM_setting_remote_settings_jpeg_jpeg_save_img` | **Dormant — Grade C** (PC Remote) | **UNSURFACED** |
| `0x059f` | `0x03f174fc` | 2 | `PRM_setting_remote_settings_heif_heif_save_img` | **Dormant — Grade C** (PC Remote) | **UNSURFACED** |
| `0x05a5` | `0x03f17524` | 2 | `PRM_setting_ftp_function` | FTP Transfer | **Modded** (Powerful6700 / Wildcard) |
| `0x05a8` | `0x03f17534` | 9 | `PRM_setting_set_server` | FTP Transfer | **Modded** (Powerful6700 / Wildcard) |
| `0x05aa` | `0x03f1753c` | 2 | `PRM_setting_auto_ftp_transfer` | FTP Transfer | **Modded** (Powerful6700 / Wildcard) |
| `0x05ac` | `0x03f17544` | 3 | `PRM_setting_raw_jh_trans_trgt` | FTP Transfer | **Modded** (Powerful6700 / Wildcard) |
| `0x05ad` | `0x03f1754c` | 2 | `PRM_setting_jpeg_jpeg_transfer_img` | FTP Transfer | **Modded** (Powerful6700 / Wildcard) |
| `0x05ae` | `0x03f17554` | 2 | `PRM_setting_heif_heif_transfer_img` | FTP Transfer | **Modded** (Powerful6700 / Wildcard) |
| `0x05af` | `0x03f1755c` | 3 | `PRM_setting_transfer_target` | FTP Transfer | **Modded** (Powerful6700 / Wildcard) |
| `0x05b0` | `0x03f17564` | 2 | `PRM_setting_ftp_power_save` | FTP Transfer | **Modded** (Powerful6700 / Wildcard) |
| `0x05bd` | `0x03f175ac` | 2 | `PRM_setting_movie_network_streaming_streaming` | **Dormant — Grade A** (RTMP/SRT) | **UNSURFACED** |
| `0x05bf` | `0x03f175bc` | 4 | `PRM_setting_delivery_image_quality_set_image_quality` | **Dormant — Grade A** (RTMP/SRT) | **UNSURFACED** |
| `0x05c0` | `0x03f175c4` | 4 | `PRM_setting_delivery_image_quality_set_resolution` | **Dormant — Grade A** (RTMP/SRT) | **UNSURFACED** |
| `0x05c1` | `0x03f175cc` | 4 | `PRM_setting_delivery_image_quality_set_frame_rate` | **Dormant — Grade A** (RTMP/SRT) | **UNSURFACED** |
| `0x05c4` | `0x03f175dc` | 2 | `PRM_setting_movie_network_streaming_movie_rec_dur_distribution` | **Dormant — Grade A** (RTMP/SRT) | **UNSURFACED** |
| `0x06a5` | `0x03f17704` | 2 | `PRM_setting_raw_output` | **Dormant — Grade B** (HDMI RAW) | **UNSURFACED** |
| `0x06a6` | `0x03f1770c` | 6 | `PRM_setting_raw_output_frame_rate` | **Dormant — Grade B** (HDMI RAW) | **UNSURFACED** |
| `0x06b6` | `0x03f1774c` | 2 | `PRM_setting_still_digital_signature` | **Dormant — Grade B** (C2PA/License) | **UNSURFACED** |
| `0x06b7` | `0x03f17754` | 2 | `PRM_setting_movie_digital_signature` | **Dormant — Grade B** (C2PA/License) | **UNSURFACED** |

### 3B. Disabled on Both α6700 2.00 & FX30 6.01 (39 PIDs — Sister Bodies: A1, A7RV, A7SIII, FX3, etc.)

| PID | Flag VA | Values | Sony Internal Name (`PRM_*`) | Verdict / Status |
| --- | --- | ---: | --- | --- |
| `0x0403`, `0x0409` | `0x03f171ac`, `0x03f171dc` | 6 | `PRM_setting_still_raw_file_type_slot{1,2}` | Hardware (dual slot) |
| `0x0411`, `0x0417`, `0x0418`, `0x042f`, `0x0436`, `0x0437` | `0x03f17204..0x03f1722c` | 8–34 | `PRM_setting_{movie,sq}_*_xavc_hs_8k*` | Hardware-impossible (26 MP sensor) |
| `0x046a..0x046d` | `0x03f17234..0x03f1724c` | 2–8 | `PRM_setting_hfr_{record_setting,frame_rate,priority_setting,rec_timing}` | Stub (0 HAITA / 0 sequences; RX-series stacked-DRAM HFR) |
| `0x0471` | `0x03f17254` | 3 | `PRM_setting_super_35mm` | Hardware-irrelevant (APS-C sensor) |
| `0x0487` | `0x03f1727c` | 2 | `PRM_setting_still_write_serial_number` | **Dormant — Grade A (UNSURFACED)** |
| `0x048e`, `0x0491`, `0x071a` | `0x03f17284`, `0x03f1729c`, `0x03f17784` | 7–25 | `PRM_setting_{menu_shooting_mode,still_exposure_mode,shooting_mode_mr}` | Mode-dial-free body UI (FX30/ZV-E1 style) |
| `0x04b5` | `0x03f17324` | 3 | `PRM_setting_px_shift_multi_shoot` | **Dormant — Grade B (Parked in Powerful6700; CP risk)** |
| `0x04bb`, `0x06b2` | `0x03f17334`, `0x03f1773c` | 2 | `PRM_setting_{silent_detail_setting_,}image_sensor_barrier` | **Modded** (Shutter When Power Off) |
| `0x04be` | `0x03f1733c` | 3 | `PRM_setting_still_shutter_type_anti_distortion_shutter` | Hardware-limited (rolling-shutter sensor) |
| `0x04cb` | `0x03f1734c` | 2 | `PRM_setting_audio_recording_level_display` | **Dormant — Grade A (UNSURFACED)** |
| `0x04d7` | `0x03f1735c` | 3 | `PRM_setting_zoom_speed` | **Dormant — Grade A (UNSURFACED)** |
| `0x04ff` | `0x03f173c4` | 73 | `PRM_setting_menu_shutter_speed` | Menu-based shutter speed (dial-less bodies) |
| `0x050f` | `0x03f1740c` | 3 | `PRM_setting_nd_filter` | Hardware-impossible (no internal ND) |
| `0x0531` | `0x03f17444` | 8 | `PRM_setting_picture_effect` | **Dormant — Grade C (UNSURFACED)** |
| `0x058e` | `0x03f174e4` | 27 | `PRM_setting_jump_method` | Playback jump/skip setting (check overlap) |
| `0x05a1`, `0x05b3`, `0x05b4` | `0x03f1750c`, `0x03f1756c`, `0x03f17574` | 2–5 | `PRM_setting_{ctrl_with_smartphone,connection_method,menu_connect_without_pairing}` | Legacy Imaging Edge Wi-Fi pairing (replaced by Creators' App) |
| `0x05a6` | `0x03f1752c` | 4 | `PRM_setting_ftp_connect_method` | **Modded** (Powerful6700 / Wildcard FTP) |
| `0x05ca`, `0x05cb`, `0x05cc` | `0x03f175fc..0x03f1760c` | 2 | `PRM_setting_{location_info_link,auto_timer_cor,auto_area_adj}` | Legacy Imaging Edge BLE GPS link (replaced by Creators' App) |
| `0x05e6` | `0x03f1761c` | 2 | `PRM_setting_ipsec_selecting` | **Dormant — Grade B (UNSURFACED)** |
| `0x0667` | `0x03f176a4` | 3 | `PRM_setting_function_ring` | Lens function ring (telephoto GM lenses) |
| `0x0684` | `0x03f176c4` | 2 | `PRM_setting_view_finder_magnifi` | **Dormant — Grade C (UNSURFACED)** |
| `0x06a7` | `0x03f17714` | 3 | `PRM_setting_color_gamut_for_raw_out` | **Dormant — Grade B (HDMI RAW — UNSURFACED)** |
| `0x06b1` | `0x03f17734` | 2 | `PRM_setting_ir_remote_ctrl` | Hardware-impossible (no IR receiver window) |

### 3C. Disabled on α6700 2.00 — Not Present in FX30 6.01 `(pid, prm_id)` Table (28 PIDs)

These exist in α6700 2.00's newer codebase lineage (shared with ZV-E1 / A9 III / A7C II / A7CR) and are **100% unsurfaced**:

| PID | Flag VA | Values | Sony Internal Name (`PRM_*`) | Verdict |
| --- | --- | ---: | --- | --- |
| `0x049e..0x04a1` | `0x03f172cc..0x03f172e4` | 5–7 | `PRM_setting_drive_mode_dial_{hi_plus,hi,mid,lo}_in_electric_shutter` | **Dormant — Grade B** (E-shutter custom fps; needs CP verification) |
| `0x04a2`, `0x04a4` | `0x03f172ec`, `0x03f172f4` | 2–5 | `PRM_setting_{self_timer_option,bracket_option}` | Physical drive-mode dial options (A1 / A9 III) |
| `0x04ab` | `0x03f172fc` | 2 | `PRM_setting_time_shift` | **Grade D — Stub only** (Pre-Capture; 0 HAITA / 0 sequences) |
| `0x04b3` | `0x03f1731c` | 2 | `PRM_setting_shutter_type_in_interval_anti_distortion_shutter` | Hardware-limited (rolling-shutter sensor) |
| `0x04b6`, `0x06cf..0x06d2` | `0x03f1732c`, `0x03f1775c..0x03f17774` | 7–8 | `PRM_setting_custom_spot_boost_set` + `PRM_shoot_set_registration_spot_boost0..3` | **Dormant — Grade B** (Continuous Shooting Speed Boost; needs CP verification) |
| `0x04c9` | `0x03f17344` | 4 | `PRM_setting_microphone_directivity` | Hardware-dependent (ZV-E1 3-capsule mic) |
| `0x04d4` | `0x03f17354` | 2 | `PRM_setting_object_follow_assist` | **Dormant — Grade B** (Auto Framing / Follow Assist) |
| `0x04f3` | `0x03f1739c` | 2 | `PRM_setting_fixed_camera_setting` | **Dormant — Grade B** (Fixed-Camera Framing) |
| `0x04f5` | `0x03f173ac` | 2 | `PRM_setting_cinematic_mode` | **Dormant — Grade B** (ZV-E1 Cinematic Vlog Mode) |
| `0x0528` | `0x03f17434` | 2 | `PRM_setting_synchro_terminal_setting` | Hardware-impossible (no PC sync port) |
| `0x0529`, `0x0735` | `0x03f1743c`, `0x03f1780c` | 2 / 26 | `PRM_setting_shift_flash_firing_timing(_on)` | **Dormant — Grade C** (Flash sync timing shift) |
| `0x05d7` | `0x03f17614` | 2 | `PRM_setting_wired_lan_connection` | **Dormant — Grade B** (USB-C Ethernet) |
| `0x069c` | `0x03f176fc` | 6 | `PRM_setting_audio_signals_volume` | **Dormant — Grade A** (Audio signal volume) |
| `0x06aa` | `0x03f1771c` | 2 | `PRM_setting_mov_hdmi_audio_output` | **Dormant — Grade A** (HDMI audio toggle) |
| `0x0720`, `0x0722..0x0725` | `0x03f177b4..0x03f177d4` | 8–15 | `PRM_setting_{still,movie,s_q}_exposure_mode_mr` + `s_q_tl_shoot_mode_mode_toggle_*` | Mode-recall & S&Q/Timelapse dial toggle variants |

---

## 4. `PRM_FEATURE_MANAGER_*` Product Matrix (α6700 `DZ` vs Sister Bodies)

Decoded from `appFw.so` state variable `0x04f21310` (22 registered parameters across 11 product classes: `LS`=A7IV, `LAX`=FX30, `ALCIN_UUD`=FX3, `DZ`=α6700, `YT`/`YS`=Vlogcam/fixed-lens classes, `GL`/`SA`/`GS`/`OS`/`TAKE_BASIC`).

| `PRM_FEATURE_MANAGER_*` | α6700 (`DZ`) | FX30 (`LAX`) | FX3 (`ALCIN_UUD`) | A7 IV (`LS`) | Implication for Modding |
| --- | --- | --- | --- | --- | --- |
| `camera_parameters` / `menu_item` | `6` (`DZ`) | `1` (`LAX`) | `2` (`ALCIN_UUD`) | `0` (`LS`) | Controls per-product menu catalogue & HAITA model-diff rules (how Cine EI Layer 3 remaps `DZ` → `LAX`). |
| `eye_face_af_gen_type` | **`GEN_TYPE_4`** | `GEN_TYPE_2` | `GEN_TYPE_2` | `GEN_TYPE_2` | α6700 has the newer AI processing unit (Gen-4 AF). |
| `heif_digital_signature` | **`SUPPORT`** | `NOT_SUPPORT` | `NOT_SUPPORT` | `NOT_SUPPORT` | α6700 `DZ` is explicitly flagged as supporting HEIF digital signatures! |
| `mecha_shutter` / `shutter_curtain` | **`AVAILABLE` / `AVAILABLE`** | `NOT_AVAILABLE` / `NOT_AVAILABLE` | `AVAILABLE` / `NOT_AVAILABLE` | `AVAILABLE` / `AVAILABLE` | Why Shutter When Power Off works natively on α6700. |
| `num_of_media_slot` / `support_cfexpress` | `SINGLE` / `NONE` | `DOUBLE` / `SLOT1_SLOT2` | `DOUBLE` / `SLOT1_SLOT2` | `DOUBLE` / `SLOT1` | Hard physical limit; explains 14 disabled dual-slot PIDs. |
| `product_concept` | `OTHER` | `OTHER` | `OTHER` | `OTHER` | `YT`/`YS` = `VLOGCAM` (Cinematic Vlog / Framing Stabilizer gates). |
| `electronic_shutter` | `ROLLING_SHUTTER` | `ROLLING_SHUTTER` | `ROLLING_SHUTTER` | `ROLLING_SHUTTER` | Global/Anti-Distortion shutter belongs to `YT`/`YS` or stacked-sensor classes. |
| `shutter_type_elec_strobe_flash` | `FIXED_OFF` | `FIXED_OFF` | `FIXED_OFF` | `FIXED_OFF` | Flash with e-shutter is forced off on rolling-shutter bodies (`NO_RESTRICTION` on `YT`/`YS`). |
| `image_size_switch_onemount` | `NOT_SUPPORT` | `NOT_SUPPORT` | `NOT_SUPPORT` | **`SUPPORT`** | Full-frame APS-C crop switch (not needed on APS-C). |
| `flash_during_drive_mode_cont_self_timer` | `AVAILABLE` | `NOT_AVAILABLE` | `AVAILABLE` | `AVAILABLE` | Already enabled on α6700. |

---

## 5. Features Present in FX30 FW 6.01 Only (Confirmed Absent from α6700 FW 2.00)

The following **31 `PRM_setting_*` parameters** exist in FX30 FW 6.01 `appFw.so` and do **not** exist in α6700 FW 2.00 `appFw.so` (because α6700 FW 2.00 was branched before Sony's 2024–2025 Cinema Line updates):

- **Shutter Angle:** `PRM_setting_mode_shutter`, `PRM_setting_shutter_angle`
- **Native Anamorphic De-Squeeze:** `PRM_setting_de_squeeze_disp`
- **XAVC S-I DCI 4K (4096×2160):** 18 parameters (`PRM_setting_{movie,sq}_{rec_frame_rate,record_setting,frame_rate}_xavc_s_i_dci_4k*`)
- **Cinema UI / Framing / Misc:** `PRM_setting_marker_display_aspect`, `PRM_setting_different_set_for_s_q_mv`, `PRM_setting_fps_fixed_variable_select`, `PRM_setting_swipe_down`, `PRM_setting_movie_steadyshot_extensions`, `PRM_setting_still_steadyshot_extensions`, `PRM_setting_fixed_camera_framing_settings_fixed_camera_framing_re_throwing`, `PRM_setting_hdmi_4k_output_setting_re_throwing`, `PRM_setting_file_format_current_value`, `PRM_setting_movie_sq_rec_frame_rate_network_streaming_for_haita`

**Takeaway:** You cannot unlock native Shutter Angle, native De-Squeeze, or native DCI 4K on α6700 FW 2.00 by flipping Sony feature-gate bytes. Any α6700 2.00 mod for those requires **custom RAM/CP code** (as Pilot did for De-Squeeze and ArcaneLantern/Wildcard did for Open Gate).

---

## 6. How to Turn Any Tier-1 Candidate into a Safe RAM-Only Prototype

Using the exact zero-flash pattern already running in `src/a6700fw/ram_engine.py` + `tools/sources/Mehanna98__sony-a6700-open-gate/src/a6700_features_ram.c`:

1. **Install local build & RE tools (one-time):**
   - **Zig 0.13+** (cross-compiles freestanding AArch64 `.so` payloads `< 64 KB` with `DT_NEEDED == 0` via `build.py`).
   - Python `.venv`: `pip install capstone unicorn pyelftools` for offline disassembly and CPU emulation before touching hardware.
2. **Trace all 4 AP layers offline on `workspace/extracted/a6700_2.00/appFw.so`:**
   - **Layer 1 (Static `.rodata`):** Flip the PID flag byte(s) in `0x03f17178..0x03f18450` (or per-value flag byte like `0x03ed654c` for `ACTIVE_PLUS`).
   - **Layer 2 (Runtime PID map):** Update the live hash-map node in `0x138BD888` (`umap_find_node`).
   - **Layer 3 (Menu permission & HAITA):** Locate the `PT_LOAD[1]` menu permission byte(s) for `DZ` (column 6) and any `PRM_HAITA_*` exclusion counter/flag pairs (always **decrement-by-1** safely, never blind-zero, to avoid `exclusion_manager.cpp:1599` underflow crashes).
   - **Layer 4 (NVRAM safety check):** Verify which `BKID_APP_*` keys the feature writes if toggled in the camera UI, so you know what to switch back to `OFF` before powering off (preventing stale NVRAM settings on stock reboot).
3. **Run a Read-Only Probe first** (`a6700_probe_ro.c` pattern) via Jiritsu to verify live preimages in `/tmp/jiritsu/rampatch.result`, then test the **RAM-only** patch (zero flash writes; 10-second battery pull = 100% factory stock).

---

## 7. Reproducing This Scan

```powershell
# Re-run the full a6700 FW 2.00 vs FX30 FW 6.01 dormant-feature scan:
.\.venv\Scripts\python.exe workspace\scan_dormant_features.py

# Re-run the 26-candidate deep C++ / BKID / HAITA forensic audit:
.\.venv\Scripts\python.exe workspace\deep_dormant_audit.py
```
