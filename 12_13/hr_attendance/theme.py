"""現代化高質感淺色儀表板主題（Palette 與 QSS 樣式表）。"""

from __future__ import annotations

PALETTE = {
    # Canvas & Surfaces
    "bg_canvas": "#F4F6FB",
    "bg_card": "#FFFFFF",
    "bg_card_subtle": "#F8FAFC",
    "bg_sidebar": "#0F172A",
    "bg_sidebar_hover": "#1E293B",
    "bg_sidebar_active": "#4F46E5",
    # Borders
    "border": "#E2E8F0",
    "border_strong": "#CBD5E1",
    # Text
    "text_primary": "#0F172A",
    "text_secondary": "#475569",
    "text_muted": "#94A3B8",
    "text_inverse": "#F8FAFC",
    # Brand & Semantic Accents
    "indigo": "#4F46E5",
    "indigo_hover": "#4338CA",
    "indigo_soft": "#EEF2FF",
    "sky": "#0EA5E9",
    "sky_soft": "#E0F2FE",
    "emerald": "#10B981",
    "emerald_dark": "#047857",
    "emerald_soft": "#D1FAE5",
    "amber": "#F59E0B",
    "amber_dark": "#B45309",
    "amber_soft": "#FEF3C7",
    "rose": "#EF4444",
    "rose_dark": "#B91C1C",
    "rose_soft": "#FEE2E2",
    "violet": "#8B5CF6",
    "violet_soft": "#EDE9FE",
}

FONT_FAMILY = '"Microsoft JhengHei UI", "Segoe UI", "PingFang TC", sans-serif'

APP_STYLESHEET = f"""
* {{
    font-family: {FONT_FAMILY};
    color: {PALETTE['text_primary']};
}}

QMainWindow, QWidget#MainCanvas {{
    background-color: {PALETTE['bg_canvas']};
}}

/* Sidebar */
QWidget#Sidebar {{
    background-color: {PALETTE['bg_sidebar']};
}}

QLabel#BrandTitle {{
    color: #FFFFFF;
    font-size: 20px;
    font-weight: 800;
    letter-spacing: 0.5px;
}}

QLabel#BrandSubtitle {{
    color: #94A3B8;
    font-size: 11px;
    font-weight: 500;
}}

QLabel#NavSectionLabel {{
    color: #64748B;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1px;
    padding-left: 14px;
    padding-top: 10px;
    padding-bottom: 4px;
}}

QPushButton[class="NavButton"] {{
    background-color: transparent;
    color: #CBD5E1;
    border: none;
    border-radius: 10px;
    text-align: left;
    padding: 11px 14px;
    font-size: 13px;
    font-weight: 600;
}}

QPushButton[class="NavButton"]:hover {{
    background-color: {PALETTE['bg_sidebar_hover']};
    color: #FFFFFF;
}}

QPushButton[class="NavButton"]:checked {{
    background-color: {PALETTE['bg_sidebar_active']};
    color: #FFFFFF;
}}

/* Cards */
QFrame[class="Card"] {{
    background-color: {PALETTE['bg_card']};
    border: 1px solid {PALETTE['border']};
    border-radius: 16px;
}}

QFrame[class="SubtleCard"] {{
    background-color: {PALETTE['bg_card_subtle']};
    border: 1px solid {PALETTE['border']};
    border-radius: 12px;
}}

QLabel#PageTitle {{
    color: {PALETTE['text_primary']};
    font-size: 24px;
    font-weight: 800;
}}

QLabel#PageSubtitle {{
    color: {PALETTE['text_secondary']};
    font-size: 13px;
}}

QLabel[class="CardTitle"] {{
    color: {PALETTE['text_primary']};
    font-size: 15px;
    font-weight: 700;
}}

QLabel[class="CardSubtitle"] {{
    color: {PALETTE['text_muted']};
    font-size: 12px;
}}

QLabel[class="KpiLabel"] {{
    color: {PALETTE['text_secondary']};
    font-size: 12px;
    font-weight: 600;
}}

QLabel[class="KpiValue"] {{
    color: {PALETTE['text_primary']};
    font-size: 30px;
    font-weight: 800;
}}

QLabel[class="KpiMeta"] {{
    color: {PALETTE['text_muted']};
    font-size: 11px;
    font-weight: 500;
}}

/* Inputs */
QLineEdit, QComboBox, QTimeEdit {{
    background-color: #FFFFFF;
    border: 1px solid {PALETTE['border_strong']};
    border-radius: 10px;
    padding: 8px 12px;
    font-size: 13px;
    color: {PALETTE['text_primary']};
    selection-background-color: {PALETTE['indigo_soft']};
    selection-color: {PALETTE['indigo']};
}}

QLineEdit:focus, QComboBox:focus, QTimeEdit:focus {{
    border: 1.5px solid {PALETTE['indigo']};
    background-color: #FFFFFF;
}}

QComboBox::drop-down {{
    border: none;
    width: 24px;
}}

QComboBox QAbstractItemView {{
    background-color: #FFFFFF;
    border: 1px solid {PALETTE['border']};
    border-radius: 8px;
    selection-background-color: {PALETTE['indigo_soft']};
    selection-color: {PALETTE['indigo']};
    padding: 4px;
}}

/* Buttons */
QFrame QPushButton[class="PrimaryButton"],
QPushButton[class="PrimaryButton"] {{
    background-color: {PALETTE['indigo']};
    color: #FFFFFF;
    border: 1px solid {PALETTE['indigo']};
    border-radius: 10px;
    padding: 9px 18px;
    font-size: 13px;
    font-weight: 700;
}}

QFrame QPushButton[class="PrimaryButton"]:hover,
QPushButton[class="PrimaryButton"]:hover {{
    background-color: {PALETTE['indigo_hover']};
    border-color: {PALETTE['indigo_hover']};
}}

QFrame QPushButton[class="PrimaryButton"]:disabled,
QPushButton[class="PrimaryButton"]:disabled {{
    background-color: #C7D2FE;
    border-color: #C7D2FE;
}}

QPushButton[class="SecondaryButton"] {{
    background-color: #FFFFFF;
    color: {PALETTE['text_primary']};
    border: 1px solid {PALETTE['border_strong']};
    border-radius: 10px;
    padding: 8px 16px;
    font-size: 13px;
    font-weight: 600;
}}

QPushButton[class="SecondaryButton"]:hover {{
    background-color: {PALETTE['bg_card_subtle']};
    border-color: {PALETTE['indigo']};
    color: {PALETTE['indigo']};
}}

QPushButton[class="DangerSoftButton"] {{
    background-color: {PALETTE['rose_soft']};
    color: {PALETTE['rose_dark']};
    border: none;
    border-radius: 8px;
    padding: 6px 12px;
    font-size: 12px;
    font-weight: 700;
}}

QPushButton[class="DangerSoftButton"]:hover {{
    background-color: #FECACA;
}}

QPushButton[class="ChipButton"] {{
    background-color: {PALETTE['bg_card_subtle']};
    color: {PALETTE['text_secondary']};
    border: 1px solid {PALETTE['border']};
    border-radius: 14px;
    padding: 5px 12px;
    font-size: 12px;
    font-weight: 600;
}}

QPushButton[class="ChipButton"]:hover {{
    background-color: {PALETTE['indigo_soft']};
    border-color: #C7D2FE;
    color: {PALETTE['indigo']};
}}

/* Tables */
QTableWidget {{
    background-color: #FFFFFF;
    border: none;
    gridline-color: #F1F5F9;
    font-size: 13px;
    selection-background-color: {PALETTE['indigo_soft']};
    selection-color: {PALETTE['text_primary']};
    outline: none;
}}

QTableWidget::item {{
    padding: 8px 10px;
    border-bottom: 1px solid #F1F5F9;
}}

QTableWidget::item:selected {{
    background-color: {PALETTE['indigo_soft']};
    color: {PALETTE['text_primary']};
}}

QHeaderView::section {{
    background-color: #F8FAFC;
    color: {PALETTE['text_secondary']};
    border: none;
    border-bottom: 1px solid {PALETTE['border']};
    padding: 10px 10px;
    font-size: 12px;
    font-weight: 700;
    text-align: left;
}}

/* Scrollbar */
QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 4px 0;
}}

QScrollBar::handle:vertical {{
    background: #CBD5E1;
    border-radius: 4px;
    min-height: 24px;
}}

QScrollBar::handle:vertical:hover {{
    background: #94A3B8;
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}

QScrollBar:horizontal {{
    background: transparent;
    height: 8px;
    margin: 0 4px;
}}

QScrollBar::handle:horizontal {{
    background: #CBD5E1;
    border-radius: 4px;
    min-width: 24px;
}}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0;
}}

/* Dialog */
QDialog {{
    background-color: {PALETTE['bg_card']};
}}

QCheckBox {{
    font-size: 13px;
    color: {PALETTE['text_secondary']};
    spacing: 8px;
}}
"""


def status_colors(status: str) -> tuple[str, str]:
    """回傳狀態標籤之 (背景色, 文字色)。"""
    mapping = {
        "正常": (PALETTE["emerald_soft"], PALETTE["emerald_dark"]),
        "遲到": (PALETTE["amber_soft"], PALETTE["amber_dark"]),
        "漏打上班": (PALETTE["rose_soft"], PALETTE["rose_dark"]),
        "漏打下班": (PALETTE["rose_soft"], PALETTE["rose_dark"]),
        "全漏打": (PALETTE["rose_soft"], PALETTE["rose_dark"]),
        "未打卡": (PALETTE["violet_soft"], "#5B21B6"),
    }
    return mapping.get(status, (PALETTE["bg_card_subtle"], PALETTE["text_secondary"]))
