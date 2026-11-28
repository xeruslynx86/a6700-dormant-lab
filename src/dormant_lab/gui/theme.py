"""Precision dark cinema-instrument theme for a6700-dormant-lab."""

BG = "#0c1015"
BG_ALT = "#10161e"
SURFACE = "#151c25"
TEXT = "#edf2f7"
MUTED = "#8b98a9"
LINE = "#243040"
LINE_STRONG = "#334459"

AMBER = "#e69a38"
AMBER_HOVER = "#f0ad54"
AMBER_DIM = "#4a3316"
SKY = "#58a6ff"
EMERALD = "#3fb950"
CORAL = "#f07167"

LAB_QSS = f"""
QWidget {{
    background-color: {BG};
    color: {TEXT};
    font-family: "Segoe UI", system-ui, sans-serif;
    font-size: 13px;
}}
QLabel {{ background: transparent; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}

#TopBar {{
    background-color: {BG_ALT};
    border-bottom: 1px solid {LINE};
}}
#AppTitle {{
    font-size: 18px;
    font-weight: 800;
    letter-spacing: -0.2px;
}}
#AppSub {{
    color: {MUTED};
    font-size: 11.5px;
}}
#BusyLabel {{
    color: {AMBER};
    font-weight: 700;
    font-size: 12px;
}}

QTabWidget::pane {{
    border: none;
    background: {BG};
}}
QTabBar::tab {{
    background: {BG_ALT};
    color: {MUTED};
    padding: 10px 18px;
    border-bottom: 2px solid transparent;
    font-weight: 700;
}}
QTabBar::tab:selected {{
    color: {TEXT};
    border-bottom: 2px solid {AMBER};
    background: {SURFACE};
}}
QTabBar::tab:hover {{
    color: {TEXT};
}}

QFrame#Card {{
    background-color: {SURFACE};
    border: 1px solid {LINE};
    border-radius: 8px;
}}
QFrame#WarnBox {{
    background-color: rgba(240, 113, 103, 0.09);
    border: 1px solid rgba(240, 113, 103, 0.42);
    border-radius: 6px;
}}
QFrame#InfoBox {{
    background-color: rgba(63, 185, 80, 0.08);
    border: 1px solid rgba(63, 185, 80, 0.35);
    border-radius: 6px;
}}

#SectionLabel {{
    color: {MUTED};
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.7px;
}}
#FeatureTitle {{
    font-size: 17px;
    font-weight: 800;
}}
#Muted {{ color: {MUTED}; }}
#WarnText {{ color: {CORAL}; font-weight: 600; }}
#Mono {{
    font-family: "Cascadia Mono", Consolas, monospace;
    font-size: 11.5px;
    color: #c8d3e0;
}}

#PillGood, #PillAmber, #PillSky, #PillWarn, #PillMuted {{
    padding: 2px 8px;
    border-radius: 4px;
    font-size: 10.5px;
    font-weight: 700;
    letter-spacing: 0.4px;
}}
#PillGood {{ color: {EMERALD}; background: rgba(63, 185, 80, 0.14); border: 1px solid rgba(63, 185, 80, 0.45); }}
#PillAmber {{ color: {AMBER}; background: rgba(230, 154, 56, 0.14); border: 1px solid rgba(230, 154, 56, 0.45); }}
#PillSky {{ color: {SKY}; background: rgba(88, 166, 255, 0.14); border: 1px solid rgba(88, 166, 255, 0.45); }}
#PillWarn {{ color: {CORAL}; background: rgba(240, 113, 103, 0.14); border: 1px solid rgba(240, 113, 103, 0.45); }}
#PillMuted {{ color: {MUTED}; background: rgba(139, 152, 169, 0.10); border: 1px solid {LINE}; }}

QListWidget {{
    background: {SURFACE};
    border: 1px solid {LINE};
    border-radius: 8px;
    outline: none;
    padding: 4px;
}}
QListWidget::item {{
    padding: 9px 10px;
    border-radius: 6px;
    margin: 2px 0px;
}}
QListWidget::item:hover {{
    background: rgba(255, 255, 255, 0.04);
}}
QListWidget::item:selected {{
    background: rgba(230, 154, 56, 0.15);
    border-left: 3px solid {AMBER};
    color: {TEXT};
}}

QLineEdit, QComboBox, QPlainTextEdit {{
    background: {BG_ALT};
    border: 1px solid {LINE};
    border-radius: 5px;
    padding: 6px 8px;
    color: {TEXT};
}}
QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus {{
    border-color: {AMBER};
}}
QComboBox QAbstractItemView {{
    background: {SURFACE};
    selection-background-color: #26384d;
}}

QTableWidget {{
    background: {BG_ALT};
    border: 1px solid {LINE};
    border-radius: 6px;
    gridline-color: {LINE};
    selection-background-color: rgba(230, 154, 56, 0.18);
}}
QHeaderView::section {{
    background: {SURFACE};
    color: {MUTED};
    border: none;
    border-bottom: 1px solid {LINE};
    padding: 6px 8px;
    font-weight: 700;
    font-size: 11px;
}}

QPushButton#PrimaryBtn {{
    background-color: {AMBER};
    color: #0c1015;
    border: none;
    border-radius: 6px;
    font-weight: 700;
    padding: 7px 13px;
}}
QPushButton#PrimaryBtn:hover {{ background-color: {AMBER_HOVER}; }}
QPushButton#PrimaryBtn:disabled {{ background-color: {AMBER_DIM}; color: {MUTED}; }}

QPushButton#SkyBtn {{
    background-color: rgba(88, 166, 255, 0.16);
    color: {SKY};
    border: 1px solid rgba(88, 166, 255, 0.45);
    border-radius: 6px;
    font-weight: 700;
    padding: 7px 12px;
}}
QPushButton#SkyBtn:hover {{ background-color: rgba(88, 166, 255, 0.25); color: {TEXT}; }}
QPushButton#SkyBtn:disabled {{ color: {LINE_STRONG}; border-color: {LINE}; background: transparent; }}

QPushButton#DangerBtn {{
    background-color: rgba(240, 113, 103, 0.14);
    color: {CORAL};
    border: 1px solid rgba(240, 113, 103, 0.45);
    border-radius: 6px;
    font-weight: 700;
    padding: 7px 12px;
}}
QPushButton#DangerBtn:hover {{ background-color: rgba(240, 113, 103, 0.24); color: {TEXT}; }}
QPushButton#DangerBtn:disabled {{ color: {LINE_STRONG}; border-color: {LINE}; background: transparent; }}

QPushButton#GhostBtn {{
    background: transparent;
    color: {TEXT};
    border: 1px solid {LINE_STRONG};
    border-radius: 6px;
    font-weight: 600;
    padding: 7px 12px;
}}
QPushButton#GhostBtn:hover {{ border-color: {AMBER}; color: {AMBER}; }}
QPushButton#GhostBtn:disabled {{ color: {LINE_STRONG}; border-color: {LINE}; }}

#ConsoleBar {{
    background-color: #090d12;
    border-top: 1px solid {LINE};
}}
QPlainTextEdit#ConsoleLog {{
    border: none;
    background-color: #080b0f;
    font-family: "Cascadia Mono", Consolas, monospace;
    font-size: 11.5px;
    color: #b4c0cf;
    padding: 6px 12px;
}}
"""
