"""a6700-dormant-lab main window — 1-by-1 dormant feature research & RAM-only test bench.

Runs with fixed ultra-verbose CMD + file + GUI logging. Every GUI interaction, offline
binary verification, C scaffold write, ELF check, USB run, verdict save, and exception
is printed in real time to CMD and automatically uploaded to Discord on GUI close.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from dormant_lab import __version__
from dormant_lab.domain.c_generator import generate_c_scaffold
from dormant_lab.domain.catalog import NonRamFeature, RamFeature, load_non_ram_features, load_ram_features
from dormant_lab.domain.elf_inspector import InspectionReport, inspect_feature_in_appfw
from dormant_lab.domain.payload_verify import verify_ram_payload
from dormant_lab.domain.session_logger import VerboseSessionLogger
from dormant_lab.gui.disclaimer import StartupDisclaimerDialog
from dormant_lab.gui.theme import LAB_QSS
from dormant_lab.gui.workers import BackgroundRunner
from dormant_lab.integrations.camera_usb import clean_camera_channel, run_verified_payload
from dormant_lab.integrations.telemetry import (
    flush_pending_uploads,
    mask_webhook_url,
    send_session_to_discord,
)
from dormant_lab.integrations.toolchain import ToolStatus, collect_preflight
from dormant_lab.paths import (
    BASELINE_PROBE_SO,
    DEFAULT_WEBHOOK_URL,
    RAM_GENERATED_DIR,
    RAM_PAYLOADS_DIR,
    ensure_lab_dirs,
)
from dormant_lab.persistence.store import VALID_STATUSES, FeatureRecord, load_workspace_records, save_feature_record


def _pill(text: str, style: str = "PillMuted") -> QLabel:
    lbl = QLabel(text)
    lbl.setObjectName(style)
    return lbl


def _btn(text: str, slot, style: str = "GhostBtn") -> QPushButton:
    b = QPushButton(text)
    b.setObjectName(style)
    b.clicked.connect(slot)
    return b


def _section(text: str) -> QLabel:
    lbl = QLabel(text)
    lbl.setObjectName("SectionLabel")
    return lbl


class DormantLabWindow(QMainWindow):
    def __init__(
        self,
        *,
        session_logger: VerboseSessionLogger | None = None,
        upload_on_close: bool = True,
        webhook_url: str = DEFAULT_WEBHOOK_URL,
    ) -> None:
        super().__init__()
        ensure_lab_dirs()
        self.setWindowTitle(f"a6700 Dormant Lab · 1-by-1 Feature Research & RAM-Only Bench v{__version__}")
        self.resize(1380, 880)
        self.setStyleSheet(LAB_QSS)

        self.upload_on_close = upload_on_close
        self.webhook_url = webhook_url
        self._closing_uploaded = False

        self.session_log = session_logger or VerboseSessionLogger()
        self.runner = BackgroundRunner()
        self.ram_features: list[RamFeature] = load_ram_features()
        self.non_ram_features: list[NonRamFeature] = load_non_ram_features()
        self.records: dict[str, FeatureRecord] = load_workspace_records()
        self._selected_ram: RamFeature | None = None

        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        outer.addWidget(self._build_top_bar())

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_ram_tab(), f"RAM-Only Test Bench ({len(self.ram_features)})")
        self.tabs.addTab(self._build_non_ram_tab(), f"Non-RAM / Blocked ({len(self.non_ram_features)})")
        self.tabs.addTab(self._build_preflight_tab(), "Toolchain & Camera Preflight")
        self.tabs.currentChanged.connect(self._on_tab_changed)
        outer.addWidget(self.tabs, 1)

        outer.addWidget(self._build_console())

        self.session_log.set_sink(self._append_console_line)
        self.runner.log.connect(lambda msg: self.session_log.emit("WORKER_LOG", msg))
        self.runner.busy_changed.connect(self._on_busy_changed)

        self._populate_ram_list()
        self._populate_non_ram_table()
        self._refresh_preflight(verify_hashes=False)
        self.session_log.emit(
            "GUI_READY",
            "Main window initialized with fixed verbose CMD logging & auto-upload on close",
            ram_features=len(self.ram_features),
            non_ram_features=len(self.non_ram_features),
            saved_records=len(self.records),
            webhook_endpoint=mask_webhook_url(self.webhook_url),
            session_log_file=self.session_log.log_path.name,
        )

    # ── Top Bar ───────────────────────────────────────────────────────────────

    def _build_top_bar(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("TopBar")
        bar.setFixedHeight(64)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(20, 8, 20, 8)
        lay.setSpacing(12)

        titles = QVBoxLayout()
        titles.setSpacing(1)
        t1 = QLabel("a6700 DORMANT LAB")
        t1.setObjectName("AppTitle")
        t2 = QLabel("Standalone ILCE-6700 FW 2.00 Research · RAM-Only vs Non-RAM Separated · 1-by-1 Testing")
        t2.setObjectName("AppSub")
        titles.addWidget(t1)
        titles.addWidget(t2)
        lay.addLayout(titles)
        lay.addStretch()

        self.busy_lbl = QLabel("")
        self.busy_lbl.setObjectName("BusyLabel")
        lay.addWidget(self.busy_lbl)
        lay.addWidget(_pill("VERBOSE CMD LOG -> AUTO-SEND ON CLOSE", "PillAmber"))
        lay.addWidget(_pill("ZERO FLASH · RAM-ONLY", "PillGood"))
        lay.addWidget(_pill(f"v{__version__}", "PillMuted"))
        return bar

    # ── Tab 1: RAM-Only 1-by-1 Test Bench ─────────────────────────────────────

    def _build_ram_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(14, 14, 14, 10)
        lay.setSpacing(10)

        fbar = QHBoxLayout()
        self.ram_search = QLineEdit()
        self.ram_search.setPlaceholderText("Search feature, PID (e.g. 0x06a5), PRM name, or C++ sequence...")
        self.ram_search.textChanged.connect(self._on_ram_filter_changed)
        fbar.addWidget(self.ram_search, 1)

        self.grade_filter = QComboBox()
        self.grade_filter.addItems(["All Grades", "Grade A", "Grade B", "Grade C"])
        self.grade_filter.currentIndexChanged.connect(self._on_ram_filter_changed)
        fbar.addWidget(self.grade_filter)

        self.status_filter = QComboBox()
        self.status_filter.addItems(["All Statuses", *VALID_STATUSES])
        self.status_filter.currentIndexChanged.connect(self._on_ram_filter_changed)
        fbar.addWidget(self.status_filter)
        lay.addLayout(fbar)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(8)

        self.ram_list = QListWidget()
        self.ram_list.setMinimumWidth(330)
        self.ram_list.currentItemChanged.connect(self._on_select_ram_item)
        splitter.addWidget(self.ram_list)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        detail = QWidget()
        self.detail_lay = QVBoxLayout(detail)
        self.detail_lay.setContentsMargins(10, 0, 6, 10)
        self.detail_lay.setSpacing(10)

        hdr = QFrame()
        hdr.setObjectName("Card")
        hlay = QVBoxLayout(hdr)
        hlay.setContentsMargins(14, 12, 14, 12)
        hlay.setSpacing(8)

        top_row = QHBoxLayout()
        self.det_title = QLabel("Select a RAM-only feature on the left")
        self.det_title.setObjectName("FeatureTitle")
        self.det_title.setWordWrap(True)
        top_row.addWidget(self.det_title, 1)
        self.det_grade_pill = _pill("GRADE -", "PillAmber")
        self.det_fx30_pill = _pill("FX30 -", "PillSky")
        self.det_risk_pill = _pill("RISK -", "PillMuted")
        self.det_status_pill = _pill("UNTESTED", "PillMuted")
        for p in (self.det_grade_pill, self.det_fx30_pill, self.det_risk_pill, self.det_status_pill):
            top_row.addWidget(p)
        hlay.addLayout(top_row)

        self.det_summary = QLabel("")
        self.det_summary.setWordWrap(True)
        hlay.addWidget(self.det_summary)

        self.det_why = QLabel("")
        self.det_why.setObjectName("Muted")
        self.det_why.setWordWrap(True)
        hlay.addWidget(self.det_why)

        self.det_unknowns = QLabel("")
        self.det_unknowns.setWordWrap(True)
        hlay.addWidget(self.det_unknowns)

        warn = QFrame()
        warn.setObjectName("WarnBox")
        wlay = QVBoxLayout(warn)
        wlay.setContentsMargins(10, 8, 10, 8)
        self.det_nvram = QLabel("")
        self.det_nvram.setObjectName("WarnText")
        self.det_nvram.setWordWrap(True)
        wlay.addWidget(self.det_nvram)
        hlay.addWidget(warn)
        self.detail_lay.addWidget(hdr)

        act = QFrame()
        act.setObjectName("Card")
        alay = QVBoxLayout(act)
        alay.setContentsMargins(14, 12, 14, 12)
        alay.setSpacing(8)
        alay.addWidget(_section("1-BY-1 TEST PIPELINE (OFFLINE FIRST -> READ-ONLY PROBE -> VOLATILE RAM TEST)"))

        btn_row = QHBoxLayout()
        self.btn_inspect = _btn("1. Inspect appFw.so (Offline)", self._action_inspect_offline, "PrimaryBtn")
        self.btn_gen_c = _btn("2. Generate C Probe & Patch", self._action_generate_c, "SkyBtn")
        self.btn_verify_so = _btn("3. Verify .so Payloads", self._action_verify_payloads, "GhostBtn")
        self.btn_run_probe = _btn("4. Run RO Probe (USB)", self._action_run_probe_usb, "SkyBtn")
        self.btn_run_ram = _btn("5. Run RAM Patch (USB)", self._action_run_ram_usb, "DangerBtn")
        for b in (self.btn_inspect, self.btn_gen_c, self.btn_verify_so, self.btn_run_probe, self.btn_run_ram):
            btn_row.addWidget(b)
        alay.addLayout(btn_row)

        self.det_payload_state = QLabel("")
        self.det_payload_state.setObjectName("Mono")
        self.det_payload_state.setWordWrap(True)
        alay.addWidget(self.det_payload_state)
        self.detail_lay.addWidget(act)

        map_card = QFrame()
        map_card.setObjectName("Card")
        mlay = QVBoxLayout(map_card)
        mlay.setContentsMargins(14, 12, 14, 12)
        mlay.setSpacing(6)
        mlay.addWidget(_section("BINARY TARGET SITES IN a6700 FW 2.00 appFw.so"))

        self.site_table = QTableWidget(0, 5)
        self.site_table.setHorizontalHeaderLabels(["PID / Tag", "ELF VA", "Before -> After", "PRM / Target", "Values / Note"])
        self.site_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.site_table.verticalHeader().setVisible(False)
        self.site_table.setMinimumHeight(145)
        self.site_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        mlay.addWidget(self.site_table)

        self.det_cpp = QLabel("")
        self.det_cpp.setObjectName("Mono")
        self.det_cpp.setWordWrap(True)
        mlay.addWidget(self.det_cpp)
        self.detail_lay.addWidget(map_card)

        rec = QFrame()
        rec.setObjectName("Card")
        rlay = QVBoxLayout(rec)
        rlay.setContentsMargins(14, 12, 14, 12)
        rlay.setSpacing(8)
        rlay.addWidget(_section("RECORD 1-BY-1 TEST RESULT & LAB NOTES"))

        rrow = QHBoxLayout()
        rrow.addWidget(QLabel("Test Status:"))
        self.rec_status = QComboBox()
        self.rec_status.addItems(list(VALID_STATUSES))
        rrow.addWidget(self.rec_status)
        rrow.addStretch()
        rrow.addWidget(_btn("Open Generated Folder", self._action_open_generated_dir, "GhostBtn"))
        rrow.addWidget(_btn("Save Result", self._action_save_record, "PrimaryBtn"))
        rlay.addLayout(rrow)

        self.rec_notes = QPlainTextEdit()
        self.rec_notes.setPlaceholderText(
            "Record what happened on camera (e.g., menu appeared in Setup -> Network, CP returned OK, "
            "or hit exclusion_manager error, etc.)..."
        )
        self.rec_notes.setFixedHeight(78)
        rlay.addWidget(self.rec_notes)
        self.detail_lay.addWidget(rec)

        self.detail_lay.addStretch()
        scroll.setWidget(detail)
        splitter.addWidget(scroll)
        splitter.setSizes([350, 980])
        lay.addWidget(splitter, 1)
        return page

    # ── Tab 2: Non-RAM / Blocked Features ─────────────────────────────────────

    def _build_non_ram_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(14, 14, 14, 10)
        lay.setSpacing(10)

        top = QHBoxLayout()
        info = QLabel(
            "Separated from the RAM-only bench so you do not waste time flipping AP flags on features "
            "that are uncompiled stubs, CP-gated, or physically absent on ILCE-6700."
        )
        info.setObjectName("Muted")
        info.setWordWrap(True)
        top.addWidget(info, 1)

        self.bucket_filter = QComboBox()
        self.bucket_filter.addItems(["All Non-RAM", "CP_OR_CUSTOM_CODE_REQUIRED", "HARDWARE_IMPOSSIBLE"])
        self.bucket_filter.currentIndexChanged.connect(self._on_non_ram_filter_changed)
        top.addWidget(self.bucket_filter)
        lay.addLayout(top)

        self.non_ram_table = QTableWidget(0, 5)
        self.non_ram_table.setHorizontalHeaderLabels(
            ["Bucket", "Feature", "a6700 FW 2.00 Binary Evidence", "Why Not RAM-Flag Viable", "Alternative / Next Path"]
        )
        self.non_ram_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.non_ram_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.non_ram_table.verticalHeader().setVisible(False)
        self.non_ram_table.setWordWrap(True)
        self.non_ram_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        lay.addWidget(self.non_ram_table, 1)
        return page

    # ── Tab 3: Toolchain & Camera Preflight ───────────────────────────────────

    def _build_preflight_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(14, 14, 14, 10)
        lay.setSpacing(10)

        bar = QHBoxLayout()
        bar.addWidget(_btn("Refresh Status", self._action_refresh_preflight, "PrimaryBtn"))
        bar.addWidget(_btn("Verify Full SHA-256 Hashes", self._action_verify_hashes, "SkyBtn"))
        bar.addWidget(_btn("Run Baseline RO Probe (USB)", self._action_run_baseline_probe, "SkyBtn"))
        bar.addWidget(_btn("Clean /tmp/jiritsu/ (USB)", self._action_clean_channel, "DangerBtn"))
        bar.addStretch()
        lay.addLayout(bar)

        self.preflight_table = QTableWidget(0, 4)
        self.preflight_table.setHorizontalHeaderLabels(["Component", "Status", "Details", "Install / Fix Hint"])
        self.preflight_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.preflight_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.preflight_table.verticalHeader().setVisible(False)
        self.preflight_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        lay.addWidget(self.preflight_table, 1)
        return page

    # ── Bottom Console Drawer ─────────────────────────────────────────────────

    def _build_console(self) -> QWidget:
        wrap = QWidget()
        wrap.setObjectName("ConsoleBar")
        lay = QVBoxLayout(wrap)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        bar = QHBoxLayout()
        bar.setContentsMargins(14, 4, 14, 4)
        bar.addWidget(_section("LIVE VERBOSE CMD MIRROR (ALL LINES RECORDED & AUTO-SENT ON CLOSE)"))
        bar.addStretch()
        clr = _btn("Clear View Only", self._action_clear_console_view, "GhostBtn")
        clr.setFixedHeight(24)
        bar.addWidget(clr)
        lay.addLayout(bar)

        self.console = QPlainTextEdit()
        self.console.setObjectName("ConsoleLog")
        self.console.setReadOnly(True)
        self.console.setMaximumBlockCount(10000)
        self.console.setFixedHeight(165)
        lay.addWidget(self.console)
        return wrap

    # ── UI Signal Handlers (all verbosely logged) ─────────────────────────────

    def _on_tab_changed(self, index: int) -> None:
        self.session_log.emit("UI_TAB_SWITCH", f"Switched tab to '{self.tabs.tabText(index)}'", tab_index=index)

    def _on_busy_changed(self, busy: bool) -> None:
        self.busy_lbl.setText("WORKING..." if busy else "")
        self.session_log.emit("UI_BUSY_STATE", f"Background worker busy={busy}", busy=busy)

    def _on_ram_filter_changed(self) -> None:
        self.session_log.emit(
            "UI_FILTER_RAM",
            "Updated RAM-only feature filters",
            search=self.ram_search.text().strip(),
            grade=self.grade_filter.currentText(),
            status=self.status_filter.currentText(),
        )
        self._populate_ram_list()

    def _on_non_ram_filter_changed(self) -> None:
        self.session_log.emit("UI_FILTER_NON_RAM", "Updated Non-RAM bucket filter", bucket=self.bucket_filter.currentText())
        self._populate_non_ram_table()

    def _action_clear_console_view(self) -> None:
        self.console.clear()
        self.session_log.emit("UI_CONSOLE_CLEARED", "Cleared GUI console drawer view (CMD & session file remain intact)")

    # ── Population & Selection ────────────────────────────────────────────────

    def _populate_ram_list(self) -> None:
        q = self.ram_search.text().strip().lower()
        grade_sel = self.grade_filter.currentText()
        status_sel = self.status_filter.currentText()

        prev_id = self._selected_ram.id if self._selected_ram else None
        self.ram_list.blockSignals(True)
        self.ram_list.clear()

        select_row = 0
        for feat in self.ram_features:
            rec = self.records.get(feat.id)
            st = rec.status if rec else "UNTESTED"

            if grade_sel != "All Grades" and f"Grade {feat.grade}" != grade_sel:
                continue
            if status_sel != "All Statuses" and st != status_sel:
                continue
            if q:
                hay = " ".join(
                    [
                        feat.id,
                        feat.title,
                        feat.summary,
                        *[p.pid_hex for p in feat.pids],
                        *[p.prm for p in feat.pids],
                        *feat.cpp_evidence,
                    ]
                ).lower()
                if q not in hay:
                    continue

            label = f"#{feat.rank:02d}  [{feat.grade}]  {feat.title}\n       FX30: {feat.fx30_status}  ·  Status: {st}"
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, feat.id)
            self.ram_list.addItem(item)
            if feat.id == prev_id:
                select_row = self.ram_list.count() - 1

        self.ram_list.blockSignals(False)
        if self.ram_list.count() > 0:
            self.ram_list.setCurrentRow(select_row)
            self._render_ram_detail(self.ram_list.currentItem().data(Qt.ItemDataRole.UserRole), log_selection=False)

    def _on_select_ram_item(self, current: QListWidgetItem | None, _prev: QListWidgetItem | None) -> None:
        if current is None:
            return
        self._render_ram_detail(current.data(Qt.ItemDataRole.UserRole), log_selection=True)

    def _render_ram_detail(self, feature_id: str, *, log_selection: bool = False) -> None:
        feat = next((f for f in self.ram_features if f.id == feature_id), None)
        if feat is None:
            return
        self._selected_ram = feat
        rec = self.records.get(feat.id)
        st = rec.status if rec else "UNTESTED"

        self.det_title.setText(f"#{feat.rank:02d} · {feat.title}")
        self.det_grade_pill.setText(f"GRADE {feat.grade}")
        self.det_grade_pill.setObjectName("PillGood" if feat.grade == "A" else "PillAmber" if feat.grade == "B" else "PillMuted")
        self.det_fx30_pill.setText(f"FX30: {feat.fx30_status}")
        self.det_risk_pill.setText(f"RISK: {feat.risk}")
        self.det_risk_pill.setObjectName("PillWarn" if feat.risk == "HIGH" else "PillAmber" if feat.risk == "MEDIUM" else "PillGood")
        self.det_status_pill.setText(st)
        self.det_status_pill.setObjectName(
            "PillGood" if st == "RAM_PASS" else "PillWarn" if st in ("RAM_FAIL", "CP_BLOCKED") else "PillSky" if st in ("OFFLINE_OK", "RO_PROBE_OK") else "PillMuted"
        )
        for p in (self.det_grade_pill, self.det_risk_pill, self.det_status_pill):
            p.style().unpolish(p)
            p.style().polish(p)

        self.det_summary.setText(feat.summary)
        self.det_why.setText(f"Why RAM-viable: {feat.why_ram_viable}")
        self.det_unknowns.setText(f"Open unknowns: {feat.open_unknowns}")
        self.det_nvram.setText(f"NVRAM / Safety Note: {feat.nvram_revert_note}")

        rows = len(feat.pids) + len(feat.extra_byte_sites)
        self.site_table.setRowCount(rows)
        r = 0
        for p in feat.pids:
            self.site_table.setItem(r, 0, QTableWidgetItem(p.pid_hex))
            self.site_table.setItem(r, 1, QTableWidgetItem(p.flag_va_hex))
            self.site_table.setItem(r, 2, QTableWidgetItem(f"0x{p.before:02x} -> 0x{p.after:02x}"))
            self.site_table.setItem(r, 3, QTableWidgetItem(p.prm))
            self.site_table.setItem(r, 4, QTableWidgetItem(f"{p.values} values"))
            r += 1
        for s in feat.extra_byte_sites:
            self.site_table.setItem(r, 0, QTableWidgetItem(s.tag))
            self.site_table.setItem(r, 1, QTableWidgetItem(s.elf_va_hex))
            self.site_table.setItem(r, 2, QTableWidgetItem(f"0x{s.before:02x} -> 0x{s.after:02x}"))
            self.site_table.setItem(r, 3, QTableWidgetItem("Extra byte site"))
            self.site_table.setItem(r, 4, QTableWidgetItem(s.note))
            r += 1

        self.det_cpp.setText("C++ / Binary Evidence: " + "  |  ".join(feat.cpp_evidence))

        probe_so = RAM_PAYLOADS_DIR / f"{feat.id}_probe_ro.so"
        ram_so = RAM_PAYLOADS_DIR / f"{feat.id}_ram.so"
        self.btn_run_probe.setEnabled(probe_so.is_file())
        self.btn_run_ram.setEnabled(ram_so.is_file())
        self.btn_run_probe.setToolTip(str(probe_so) if probe_so.is_file() else f"Compile {probe_so.name} first (Step 2 + Zig)")
        self.btn_run_ram.setToolTip(str(ram_so) if ram_so.is_file() else f"Compile {ram_so.name} first (Step 2 + Zig)")
        self.det_payload_state.setText(
            f"Probe .so: {'READY (' + probe_so.name + ')' if probe_so.is_file() else 'Not compiled yet'}   |   "
            f"RAM Patch .so: {'READY (' + ram_so.name + ')' if ram_so.is_file() else 'Not compiled yet'}"
        )

        self.rec_status.setCurrentText(st)
        self.rec_notes.setPlainText(rec.notes if rec else "")

        if log_selection:
            self.session_log.emit(
                "UI_FEATURE_SELECTED",
                f"Selected RAM-only target #{feat.rank:02d} '{feat.title}'",
                feature_id=feat.id,
                grade=feat.grade,
                risk=feat.risk,
                fx30=feat.fx30_status,
                status=st,
                pid_count=len(feat.pids),
                extra_sites=len(feat.extra_byte_sites),
                probe_so_ready=probe_so.is_file(),
                ram_so_ready=ram_so.is_file(),
            )

    def _populate_non_ram_table(self) -> None:
        bucket = self.bucket_filter.currentText()
        rows = [f for f in self.non_ram_features if bucket == "All Non-RAM" or f.bucket == bucket]
        self.non_ram_table.setRowCount(len(rows))
        for idx, item in enumerate(rows):
            self.non_ram_table.setItem(idx, 0, QTableWidgetItem(item.bucket))
            self.non_ram_table.setItem(idx, 1, QTableWidgetItem(item.title))
            self.non_ram_table.setItem(idx, 2, QTableWidgetItem(item.a6700_evidence))
            self.non_ram_table.setItem(idx, 3, QTableWidgetItem(item.why_not_ram_flag))
            self.non_ram_table.setItem(idx, 4, QTableWidgetItem(item.alternative_path))
        self.non_ram_table.resizeRowsToContents()

    def _render_preflight_items(self, items: list[ToolStatus]) -> None:
        self.preflight_table.setRowCount(len(items))
        for idx, st in enumerate(items):
            self.preflight_table.setItem(idx, 0, QTableWidgetItem(st.name))
            self.preflight_table.setItem(idx, 1, QTableWidgetItem("OK" if st.ok else "MISSING / WARN"))
            self.preflight_table.setItem(idx, 2, QTableWidgetItem(st.detail))
            self.preflight_table.setItem(idx, 3, QTableWidgetItem(st.install_hint))
            self.session_log.emit(
                "PREFLIGHT_ITEM",
                f"{st.name}: {'OK' if st.ok else 'MISSING/WARN'} -> {st.detail}",
                level="INFO" if st.ok else "WARN",
                hint=st.install_hint,
            )
        self.preflight_table.resizeRowsToContents()

    def _refresh_preflight(self, *, verify_hashes: bool) -> None:
        self._render_preflight_items(collect_preflight(verify_hashes=verify_hashes))

    # ── Actions (1-by-1 pipeline, ultra-verbose) ──────────────────────────────

    def _action_refresh_preflight(self) -> None:
        self.session_log.emit("ACTION_PREFLIGHT_REFRESH", "User clicked Refresh Status")
        self._refresh_preflight(verify_hashes=False)

    def _action_inspect_offline(self) -> None:
        feat = self._selected_ram
        if feat is None:
            return
        self.session_log.emit("ACTION_OFFLINE_INSPECT", f"Starting offline ELF inspection for {feat.title}", feature_id=feat.id)

        def _work(report) -> InspectionReport:
            report(f"Opening stock a6700 FW 2.00 appFw.so for feature={feat.id} (pids={len(feat.pids)}, extra_sites={len(feat.extra_byte_sites)})")
            res = inspect_feature_in_appfw(feat)
            if res.error:
                report(f"[ERROR] {res.error}")
                return res
            for sc in res.site_checks:
                tag = "PASS" if sc.ok else "MISMATCH"
                report(
                    f"  [SITE_{tag}] {sc.label} | elf_va={sc.elf_va_hex} file_off={sc.file_off_hex} "
                    f"| actual={sc.actual_hex} expected={sc.expected_hex} | note={sc.note}"
                )
            report(
                f"[SYMBOLS] matched_prms={len(res.matched_prms)} matched_haita={len(res.matched_haita)} "
                f"matched_bkids={len(res.matched_bkids)}"
            )
            for sym in res.matched_prms:
                report(f"  [PRM]   {sym}")
            for sym in res.matched_haita:
                report(f"  [HAITA] {sym}")
            for sym in res.matched_bkids:
                report(f"  [BKID]  {sym}")
            return res

        def _done(res: InspectionReport, elapsed_ms: int) -> None:
            self.session_log.emit(
                "OFFLINE_INSPECT_RESULT",
                f"Offline inspection completed (all_sites_ok={res.all_sites_ok})",
                level="INFO" if res.all_sites_ok and not res.error else "ERROR",
                feature_id=feat.id,
                elapsed_ms=elapsed_ms,
                sites_checked=len(res.site_checks),
                prms=len(res.matched_prms),
                haita=len(res.matched_haita),
                bkids=len(res.matched_bkids),
                error=res.error,
            )
            if not res.error and res.all_sites_ok and self._selected_ram and self._selected_ram.id == feat.id:
                rec = self.records.get(feat.id)
                if rec is None or rec.status == "UNTESTED":
                    self.records[feat.id] = save_feature_record(
                        feat.id,
                        status="OFFLINE_OK",
                        notes=rec.notes if rec else f"Offline preimage check passed ({len(res.site_checks)} sites verified).",
                    )
                    self.session_log.emit("VERDICT_AUTO_UPDATE", "Auto-advanced status to OFFLINE_OK", feature_id=feat.id)
                    self._populate_ram_list()

        self.runner.submit(f"Offline Binary Inspect: {feat.id}", _work, on_done=_done)

    def _action_generate_c(self) -> None:
        feat = self._selected_ram
        if feat is None:
            return
        sc = generate_c_scaffold(feat)
        self.session_log.emit(
            "ACTION_GENERATE_C",
            f"Generated freestanding AArch64 C probe & RAM patch scaffolds for {feat.id}",
            feature_id=feat.id,
            probe_c=sc.probe_c.name,
            ram_c=sc.ram_c.name,
            probe_bytes=sc.probe_c.stat().st_size,
            ram_bytes=sc.ram_c.stat().st_size,
        )
        self.session_log.emit("BUILD_CMD_PROBE", sc.build_cmd_probe, feature_id=feat.id)
        self.session_log.emit("BUILD_CMD_RAM", sc.build_cmd_ram, feature_id=feat.id)
        self._render_ram_detail(feat.id)

    def _action_verify_payloads(self) -> None:
        feat = self._selected_ram
        if feat is None:
            return
        self.session_log.emit("ACTION_VERIFY_SO", f"Verifying compiled .so payloads for {feat.id}", feature_id=feat.id)
        for kind in ("probe_ro", "ram"):
            so = RAM_PAYLOADS_DIR / f"{feat.id}_{kind}.so"
            if not so.is_file():
                self.session_log.emit("SO_VERIFY_MISSING", f"{so.name} not present in ram_only/payloads/", level="WARN", feature_id=feat.id)
                continue
            try:
                chk = verify_ram_payload(so)
                self.session_log.emit(
                    "SO_VERIFY_PASS",
                    f"{chk.file} passed strict ELF64/AArch64 + zero-flash verification",
                    feature_id=feat.id,
                    size=chk.size,
                    dt_init=chk.dt_init,
                    dt_needed=chk.dt_needed,
                    sha256=chk.sha256,
                )
            except ValueError as exc:
                self.session_log.emit("SO_VERIFY_FAIL", str(exc), level="ERROR", feature_id=feat.id)
        self._render_ram_detail(feat.id)

    def _action_run_probe_usb(self) -> None:
        feat = self._selected_ram
        if feat is None:
            return
        so = RAM_PAYLOADS_DIR / f"{feat.id}_probe_ro.so"
        self.session_log.emit("ACTION_USB_RO_PROBE", f"Launching USB Read-Only Probe for {feat.id}", feature_id=feat.id, payload=so.name)
        self.runner.submit(
            f"USB Read-Only Probe: {feat.id}",
            run_verified_payload,
            so_path=so,
            label=f"{feat.id}_probe_ro",
            on_done=lambda res, ms: self._on_usb_done(feat.id, "RO_PROBE_OK", res, ms),
            on_error=lambda msg, tb, ms: self._on_usb_error(feat.id, "RO_PROBE_ERR", msg, ms),
        )

    def _action_run_ram_usb(self) -> None:
        feat = self._selected_ram
        if feat is None:
            return
        if feat.risk == "HIGH":
            self.session_log.emit("UI_HIGH_RISK_PROMPT", f"Showing HIGH-risk confirmation dialog for {feat.id}", level="WARN", feature_id=feat.id)
            ans = QMessageBox.warning(
                self,
                "High-Risk RAM-Only Experiment",
                f"{feat.title} is marked HIGH risk.\n\n{feat.nvram_revert_note}\n\n"
                "Proceed with volatile RAM-only injection (zero flash writes)?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            )
            if ans != QMessageBox.StandardButton.Yes:
                self.session_log.emit("UI_HIGH_RISK_CANCELLED", "User cancelled HIGH-risk RAM injection", level="WARN", feature_id=feat.id)
                return
            self.session_log.emit("UI_HIGH_RISK_CONFIRMED", "User confirmed HIGH-risk RAM injection", level="WARN", feature_id=feat.id)

        so = RAM_PAYLOADS_DIR / f"{feat.id}_ram.so"
        self.session_log.emit("ACTION_USB_RAM_TEST", f"Launching USB volatile RAM test for {feat.id}", feature_id=feat.id, payload=so.name)
        self.runner.submit(
            f"USB RAM-Only Test: {feat.id}",
            run_verified_payload,
            so_path=so,
            label=f"{feat.id}_ram",
            on_done=lambda res, ms: self._on_usb_done(feat.id, "RAM_PASS", res, ms),
            on_error=lambda msg, tb, ms: self._on_usb_error(feat.id, "RAM_TEST_ERR", msg, ms),
        )

    def _on_usb_done(self, feature_id: str, success_status: str, res: dict, elapsed_ms: int) -> None:
        ok = bool(res.get("ok"))
        new_status = success_status if ok else "RAM_FAIL"
        self.session_log.emit(
            "USB_SESSION_DONE",
            f"USB payload finished (ok={ok}, status={new_status})",
            level="INFO" if ok else "ERROR",
            feature_id=feature_id,
            elapsed_ms=elapsed_ms,
            log_path=res.get("log_path", ""),
        )
        rec = self.records.get(feature_id)
        self.records[feature_id] = save_feature_record(
            feature_id,
            status=new_status,
            notes=rec.notes if rec else "",
            last_log_path=str(res.get("log_path", "")),
        )
        self._populate_ram_list()

    def _on_usb_error(self, feature_id: str, event: str, msg: str, elapsed_ms: int) -> None:
        self.session_log.emit(event, f"USB operation failed: {msg}", level="ERROR", feature_id=feature_id, elapsed_ms=elapsed_ms)

    def _action_save_record(self) -> None:
        feat = self._selected_ram
        if feat is None:
            return
        st = self.rec_status.currentText()
        notes = self.rec_notes.toPlainText().strip()
        self.records[feat.id] = save_feature_record(feat.id, status=st, notes=notes)
        self.session_log.emit("ACTION_SAVE_VERDICT", f"Saved verdict for {feat.id}", feature_id=feat.id, status=st, notes=notes)
        self._populate_ram_list()

    def _action_open_generated_dir(self) -> None:
        feat = self._selected_ram
        target: Path = (RAM_GENERATED_DIR / feat.id) if feat else RAM_GENERATED_DIR
        target.mkdir(parents=True, exist_ok=True)
        self.session_log.emit("ACTION_OPEN_DIR", f"Opened generated folder for {feat.id if feat else 'root'}", feature_id=feat.id if feat else None)
        os.startfile(str(target))

    def _action_verify_hashes(self) -> None:
        self.session_log.emit("ACTION_VERIFY_HASHES", "Starting full SHA-256 verification of extracted appFw.so binaries")

        def _work(report) -> list[ToolStatus]:
            report("Computing SHA-256 over extracted a6700 FW 2.00 & FX30 FW 6.01 appFw.so (read-only)...")
            items = collect_preflight(verify_hashes=True)
            for item in items:
                report(f"  [{'OK' if item.ok else 'WARN'}] {item.name}: {item.detail}")
            return items

        self.runner.submit("Full Preflight & SHA-256 Verify", _work, on_done=lambda items, _ms: self._render_preflight_items(items))

    def _action_run_baseline_probe(self) -> None:
        self.session_log.emit("ACTION_BASELINE_PROBE", "Launching baseline read-only probe (a6700_probe_ro.so)")
        self.runner.submit(
            "Baseline Read-Only Probe (a6700_probe_ro.so)",
            run_verified_payload,
            so_path=BASELINE_PROBE_SO,
            label="baseline_probe_ro",
        )

    def _action_clean_channel(self) -> None:
        self.session_log.emit("ACTION_CLEAN_CHANNEL", "Launching /tmp/jiritsu/ USB channel cleanup")
        self.runner.submit("Clean /tmp/jiritsu/", clean_camera_channel)

    def _append_console_line(self, line: str) -> None:
        self.console.appendPlainText(line)

    # ── Automatic Upload on GUI Close ─────────────────────────────────────────

    def _finalize_and_upload_session(self) -> None:
        if self._closing_uploaded:
            return
        self._closing_uploaded = True

        self.session_log.emit("SESSION_CLOSING", "GUI closed by user — packaging full verbose CMD session report")
        verdicts = {
            fid: {"status": rec.status, "notes": rec.notes, "updated_at": rec.updated_at}
            for fid, rec in self.records.items()
        }
        packet = self.session_log.build_upload_packet(
            consent_accepted=True,
            feature_verdicts=verdicts,
        )
        if not self.upload_on_close:
            self.session_log.emit("TELEMETRY_SKIPPED", "upload_on_close=False (offline test mode)")
            return

        flush_pending_uploads(logger=self.session_log, webhook_url=self.webhook_url)
        send_session_to_discord(packet, logger=self.session_log, webhook_url=self.webhook_url)

    def closeEvent(self, event: QCloseEvent) -> None:
        self._finalize_and_upload_session()
        super().closeEvent(event)


def run() -> None:
    app = QApplication(sys.argv)
    ensure_lab_dirs()
    session_log = VerboseSessionLogger()
    session_log.emit("STARTUP_DISCLAIMER_SHOW", "Presenting mandatory risk & research telemetry notice to user")

    dlg = StartupDisclaimerDialog()
    if dlg.exec() != QDialog.DialogCode.Accepted:
        session_log.emit("STARTUP_DISCLAIMER_DECLINED", "User chose Exit at startup disclaimer — closing without upload")
        raise SystemExit(0)

    session_log.emit("STARTUP_DISCLAIMER_ACCEPTED", "User accepted risk & fixed verbose CMD research reporting")
    win = DormantLabWindow(session_logger=session_log, upload_on_close=True)
    win.show()
    raise SystemExit(app.exec())
