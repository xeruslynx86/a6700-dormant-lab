"""Offline verification suite for a6700-dormant-lab (zero USB contact, zero external network)."""
from __future__ import annotations

import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from dormant_lab.domain.c_generator import generate_c_scaffold
from dormant_lab.domain.catalog import get_ram_feature, load_non_ram_features, load_ram_features
from dormant_lab.domain.elf_inspector import inspect_feature_in_appfw
from dormant_lab.domain.payload_verify import verify_ram_payload
from dormant_lab.domain.session_logger import VerboseSessionLogger, scrub_sensitive_text
from dormant_lab.gui.app import DormantLabWindow
from dormant_lab.gui.disclaimer import CREATOR_NOTICE_TEXT, StartupDisclaimerDialog
from dormant_lab.integrations.telemetry import (
    flush_pending_uploads,
    mask_webhook_url,
    send_session_to_discord,
)
from dormant_lab.paths import A6700_APPFW_PATH, BASELINE_PROBE_SO
from dormant_lab.persistence.store import load_workspace_records, save_feature_record


def test_catalogs_are_strictly_separated() -> None:
    ram = load_ram_features()
    non_ram = load_non_ram_features()
    assert len(ram) == 14
    assert len(non_ram) == 13

    ram_ids = {f.id for f in ram}
    non_ram_ids = {f.id for f in non_ram}
    assert ram_ids.isdisjoint(non_ram_ids)
    assert {f.bucket for f in non_ram} == {"CP_OR_CUSTOM_CODE_REQUIRED", "HARDWARE_IMPOSSIBLE"}


@pytest.mark.skipif(not A6700_APPFW_PATH.is_file(), reason="Extracted a6700 appFw.so not present")
def test_all_ram_catalog_preimages_match_stock_appfw() -> None:
    raw_cache = A6700_APPFW_PATH.read_bytes()
    for feat in load_ram_features():
        report = inspect_feature_in_appfw(feat, raw_cache=raw_cache)
        assert not report.error, f"{feat.id}: {report.error}"
        assert report.all_sites_ok, f"{feat.id} preimage mismatch: {report.site_checks}"
        assert (
            len(report.matched_prms) + len(report.matched_haita) + len(report.matched_bkids) > 0
        ), f"{feat.id}: expected binary symbols in appFw.so"


def test_c_generator_produces_probe_and_ram_scaffolds(tmp_path: Path) -> None:
    feat = get_ram_feature("network_streaming")
    sc = generate_c_scaffold(feat, out_root=tmp_path)
    assert sc.probe_c.is_file()
    assert sc.ram_c.is_file()
    probe_txt = sc.probe_c.read_text(encoding="utf-8")
    ram_txt = sc.ram_c.read_text(encoding="utf-8")
    assert "0x03f175acULL" in probe_txt
    assert "0x05bdU" in probe_txt
    assert "cow_write" in ram_txt


@pytest.mark.skipif(not BASELINE_PROBE_SO.is_file(), reason="Baseline probe .so not present")
def test_payload_verifier_accepts_baseline_and_rejects_flash_marker(tmp_path: Path) -> None:
    chk = verify_ram_payload(BASELINE_PROBE_SO)
    assert chk.ok
    assert chk.dt_needed == 0

    tainted = tmp_path / "tainted.so"
    tainted.write_bytes(BASELINE_PROBE_SO.read_bytes() + b"/dev/nflasha15")
    with pytest.raises(ValueError, match="forbidden flash-path marker"):
        verify_ram_payload(tainted)


def test_persistence_isolates_by_workspace_id(tmp_path: Path) -> None:
    store = tmp_path / "results.json"
    save_feature_record("network_streaming", status="OFFLINE_OK", notes="ws1 note", workspace_id="ws-1", store_path=store)
    save_feature_record("network_streaming", status="RAM_PASS", notes="ws2 note", workspace_id="ws-2", store_path=store)

    r1 = load_workspace_records(workspace_id="ws-1", store_path=store)
    r2 = load_workspace_records(workspace_id="ws-2", store_path=store)
    assert r1["network_streaming"].status == "OFFLINE_OK"
    assert r2["network_streaming"].status == "RAM_PASS"


def test_verbose_logger_scrubs_usernames_and_builds_packet(tmp_path: Path) -> None:
    slog = VerboseSessionLogger(sessions_dir=tmp_path, echo_stdout=False)
    slog.emit("TEST_ACTION", r"Loaded file from C:\Users\SecretName\Desktop\appFw.so", feature_id="network_streaming")
    slog.emit("TEST_ERR", "Simulated failure", level="ERROR", feature_id="network_streaming")

    pkt = slog.build_upload_packet(
        consent_accepted=True,
        feature_verdicts={"network_streaming": {"status": "OFFLINE_OK", "notes": "ok"}},
    )
    assert pkt["summary"]["error_count"] == 1
    assert "network_streaming" in pkt["summary"]["features_touched"]
    assert "SecretName" not in pkt["cmd_log"]
    assert r"C:\Users\<USER>" in pkt["cmd_log"]
    assert scrub_sensitive_text("/home/alice/test.log") == "/home/<USER>/test.log"


def test_discord_webhook_upload_and_offline_queue_flush(tmp_path: Path) -> None:
    received: list[tuple[str, bytes]] = []

    class _Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length)
            received.append((self.headers.get("Content-Type", ""), body))
            self.send_response(204)
            self.end_headers()

        def log_message(self, _fmt: str, *_args) -> None:
            pass

    srv = HTTPServer(("127.0.0.1", 0), _Handler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()

    try:
        slog = VerboseSessionLogger(sessions_dir=tmp_path / "sessions", echo_stdout=False)
        slog.emit("UI_TEST", "Clicked inspect", feature_id="hdmi_raw_16bit")
        pkt = slog.build_upload_packet(consent_accepted=True)

        # 1. Unconfigured URL queues offline
        pending_dir = tmp_path / "pending"
        q_res = send_session_to_discord(pkt, logger=slog, webhook_url="", pending_dir=pending_dir)
        assert not q_res.ok
        assert Path(q_res.queued_path).is_file()

        # 2. Flush delivers multipart embed + .log attachment to local mock Discord webhook
        url = f"http://127.0.0.1:{port}/api/webhooks/123456789/supersecrettokenvalue"
        assert "supersecrettokenvalue" not in mask_webhook_url(url)
        sent, remaining = flush_pending_uploads(logger=slog, webhook_url=url, pending_dir=pending_dir)
        assert sent == 1
        assert remaining == 0
        assert len(received) == 1
        ctype, raw_body = received[0]
        assert ctype.startswith("multipart/form-data; boundary=")
        assert b'name="payload_json"' in raw_body
        assert b'name="files[0]"; filename="a6700_session_' in raw_body
        assert b"hdmi_raw_16bit" in raw_body
    finally:
        srv.shutdown()
        srv.server_close()


def test_gui_disclaimer_and_window_close_upload(tmp_path: Path) -> None:
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    app = QApplication.instance() or QApplication([])

    dlg = StartupDisclaimerDialog()
    assert "[use this tool at your own risks]" in CREATOR_NOTICE_TEXT
    assert "uploaded in github as supporting document" in CREATOR_NOTICE_TEXT
    dlg.close()

    slog = VerboseSessionLogger(sessions_dir=tmp_path / "sessions", echo_stdout=False)
    win = DormantLabWindow(session_logger=slog, upload_on_close=False)
    assert win.ram_list.count() == 14
    assert win.non_ram_table.rowCount() == 13
    assert win.preflight_table.rowCount() >= 8
    win.close()
    app.processEvents()
    assert "SESSION_CLOSING" in slog.log_path.read_text(encoding="utf-8")
