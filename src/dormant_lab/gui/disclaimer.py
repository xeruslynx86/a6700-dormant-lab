"""Mandatory startup risk & research telemetry disclosure modal (no opt-out toggle)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from dormant_lab.gui.theme import LAB_QSS

CREATOR_NOTICE_TEXT = (
    "[use this tool at your own risks]\n\n"
    "message from the creator:\n\n"
    "we users paid for the whole camera plus its firmware so let us have the "
    "motherfucking features that the device can actually do. with that said, "
    "if your continuing, then thanks for taking part of this research, its a "
    "big risk youre taking and i myself can relate to that, with that said, "
    "this gui is running with cmd, that cmd contains all of your actions inside "
    "the gui, what happened, what is applied, what is the error (if theres one), "
    "and when it happend, it will then collect those cmd logs to be uploaded in "
    "github as supporting document for the research, this is for other developers "
    "be able to contribute and logs will infinitely help us out."
)


class StartupDisclaimerDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("a6700 Dormant Lab · Use At Your Own Risk")
        self.setModal(True)
        self.setMinimumWidth(640)
        self.setStyleSheet(LAB_QSS)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 20)
        lay.setSpacing(14)

        hdr = QLabel("USE THIS TOOL AT YOUR OWN RISKS")
        hdr.setObjectName("WarnText")
        hdr.setStyleSheet("font-size: 16px; font-weight: 800; letter-spacing: 0.6px;")
        hdr.setAlignment(Qt.AlignmentFlag.AlignLeft)
        lay.addWidget(hdr)

        box = QFrame()
        box.setObjectName("WarnBox")
        blay = QVBoxLayout(box)
        blay.setContentsMargins(16, 14, 16, 14)

        body = QLabel(CREATOR_NOTICE_TEXT)
        body.setWordWrap(True)
        body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        body.setStyleSheet("font-size: 13px; line-height: 1.45;")
        blay.addWidget(body)
        lay.addWidget(box)

        foot = QLabel(
            "Continuing launches the GUI with fixed ultra-verbose CMD logging. "
            "Everything printed in the CMD window is automatically sent as a research log when you close the GUI."
        )
        foot.setObjectName("Muted")
        foot.setWordWrap(True)
        lay.addWidget(foot)

        btn_row = QHBoxLayout()
        btn_row.addStretch()

        exit_btn = QPushButton("Exit (Do Not Continue)")
        exit_btn.setObjectName("GhostBtn")
        exit_btn.clicked.connect(self.reject)
        btn_row.addWidget(exit_btn)

        cont_btn = QPushButton("I Understand & Continue")
        cont_btn.setObjectName("PrimaryBtn")
        cont_btn.setDefault(True)
        cont_btn.clicked.connect(self.accept)
        btn_row.addWidget(cont_btn)

        lay.addLayout(btn_row)
