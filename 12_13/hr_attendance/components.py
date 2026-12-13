"""可重複使用的高質感 UI 元件（KPI 卡片、圓角卡片、狀態徽章、員工頭像、美化表格）。"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from theme import PALETTE, status_colors


def apply_soft_shadow(widget: QWidget, blur: int = 20, offset_y: int = 4, alpha: int = 16) -> None:
    shadow = QGraphicsDropShadowEffect(widget)
    shadow.setBlurRadius(blur)
    shadow.setOffset(0, offset_y)
    shadow.setColor(QColor(15, 23, 42, alpha))
    widget.setGraphicsEffect(shadow)


class CardFrame(QFrame):
    """純白圓角卡片，帶極淡邊框與柔和陰影。"""

    def __init__(self, parent: QWidget | None = None, subtle: bool = False) -> None:
        super().__init__(parent)
        self.setProperty("class", "SubtleCard" if subtle else "Card")
        if not subtle:
            apply_soft_shadow(self, blur=18, offset_y=4, alpha=14)


def style_primary_button(btn) -> None:
    """直接套用主按鈕樣式，確保在陰影卡片內亦能正確顯示靛藍底色。"""
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.setStyleSheet(
        f"""
        QPushButton {{
            background-color: {PALETTE['indigo']};
            color: #FFFFFF;
            border: none;
            border-radius: 10px;
            padding: 9px 18px;
            font-size: 13px;
            font-weight: 700;
        }}
        QPushButton:hover {{
            background-color: {PALETTE['indigo_hover']};
        }}
        QPushButton:disabled {{
            background-color: #C7D2FE;
        }}
        """
    )


class KpiCard(CardFrame):
    """現代化 KPI 指標卡片（左側色帶強調 + 圖示徽章 + 大數字 + 說明）。"""

    def __init__(
        self,
        title: str,
        value: str = "0",
        meta: str = "",
        accent: str = PALETTE["indigo"],
        soft_bg: str = PALETTE["indigo_soft"],
        icon_text: str = "●",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setMinimumHeight(118)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(6)

        top = QHBoxLayout()
        top.setSpacing(10)

        self._label = QLabel(title)
        self._label.setProperty("class", "KpiLabel")
        top.addWidget(self._label)
        top.addStretch()

        badge = QLabel(icon_text)
        badge.setFixedSize(34, 34)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setStyleSheet(
            f"""
            background-color: {soft_bg};
            color: {accent};
            border-radius: 10px;
            font-size: 15px;
            font-weight: 800;
            """
        )
        top.addWidget(badge)
        root.addLayout(top)

        self._value = QLabel(value)
        self._value.setProperty("class", "KpiValue")
        self._value.setStyleSheet(f"color: {PALETTE['text_primary']};")
        root.addWidget(self._value)

        self._meta = QLabel(meta)
        self._meta.setProperty("class", "KpiMeta")
        root.addWidget(self._meta)

        # Bottom subtle accent bar
        bar = QFrame()
        bar.setFixedHeight(3)
        bar.setFixedWidth(44)
        bar.setStyleSheet(f"background-color: {accent}; border-radius: 2px;")
        root.addWidget(bar)

    def set_value(self, value: str, meta: str | None = None) -> None:
        self._value.setText(value)
        if meta is not None:
            self._meta.setText(meta)


class EmployeeAvatar(QLabel):
    """圓形員工姓名頭像。"""

    COLORS = (
        ("#EEF2FF", "#4338CA"),
        ("#E0F2FE", "#0369A1"),
        ("#D1FAE5", "#047857"),
        ("#FEF3C7", "#B45309"),
        ("#FCE7F3", "#BE185D"),
        ("#EDE9FE", "#6D28D9"),
    )

    def __init__(self, name: str = "?", size: int = 44, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.set_name(name, size)

    def set_name(self, name: str, size: int | None = None) -> None:
        sz = size or self.width()
        clean = name.strip() or "?"
        text = clean[-2:] if len(clean) >= 2 else clean
        bg, fg = self.COLORS[sum(ord(ch) for ch in clean) % len(self.COLORS)]
        self.setText(text)
        self.setStyleSheet(
            f"""
            background-color: {bg};
            color: {fg};
            border-radius: {sz // 2}px;
            font-size: {max(sz // 3, 12)}px;
            font-weight: 800;
            """
        )


def make_status_pill(text: str) -> QWidget:
    """建立用於表格儲存格內的膠囊狀狀態徽章。"""
    bg, fg = status_colors(text)
    container = QWidget()
    container.setStyleSheet("background: transparent;")
    layout = QHBoxLayout(container)
    layout.setContentsMargins(4, 4, 4, 4)
    layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

    pill = QLabel(text)
    pill.setMinimumWidth(72)
    pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
    pill.setStyleSheet(
        f"""
        background-color: {bg};
        color: {fg};
        border-radius: 10px;
        padding: 3px 10px;
        font-size: 11px;
        font-weight: 700;
        """
    )
    layout.addWidget(pill)
    return container


def make_employee_cell(emp_id: str, name: str) -> QWidget:
    """建立含迷你頭像、姓名與工號的表格儲存格。"""
    container = QWidget()
    container.setStyleSheet("background: transparent;")
    layout = QHBoxLayout(container)
    layout.setContentsMargins(6, 4, 6, 4)
    layout.setSpacing(10)
    layout.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

    avatar = EmployeeAvatar(name, 28)
    layout.addWidget(avatar)

    text_col = QVBoxLayout()
    text_col.setSpacing(0)
    name_lbl = QLabel(name)
    name_lbl.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {PALETTE['text_primary']};")
    id_lbl = QLabel(emp_id)
    id_lbl.setStyleSheet(f"font-size: 10px; color: {PALETTE['text_muted']};")
    text_col.addWidget(name_lbl)
    text_col.addWidget(id_lbl)
    layout.addLayout(text_col)
    return container


def make_rate_bar_cell(rate_pct: float, has_data: bool = True) -> QWidget:
    """建立內嵌水平準時率進度條與百分比文字的儲存格。"""
    container = QWidget()
    container.setStyleSheet("background: transparent;")
    layout = QHBoxLayout(container)
    layout.setContentsMargins(8, 6, 8, 6)
    layout.setSpacing(8)
    layout.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

    if not has_data:
        lbl = QLabel("無紀錄")
        lbl.setStyleSheet(f"font-size: 11px; color: {PALETTE['text_muted']}; font-weight: 600;")
        layout.addWidget(lbl)
        return container

    clamped = max(0.0, min(100.0, rate_pct))
    if clamped >= 80:
        bar_color, text_color = PALETTE["emerald"], PALETTE["emerald_dark"]
    elif clamped >= 50:
        bar_color, text_color = PALETTE["amber"], PALETTE["amber_dark"]
    else:
        bar_color, text_color = PALETTE["rose"], PALETTE["rose_dark"]

    track = QFrame()
    track.setFixedSize(56, 8)
    track.setStyleSheet("background-color: #E2E8F0; border-radius: 4px; border: none;")
    fill_w = max(int(round(56 * clamped / 100.0)), 4 if clamped > 0 else 0)
    if fill_w > 0:
        fill = QFrame(track)
        fill.setGeometry(0, 0, fill_w, 8)
        fill.setStyleSheet(f"background-color: {bar_color}; border-radius: 4px; border: none;")
    layout.addWidget(track)

    pct_lbl = QLabel(f"{clamped:.1f}%")
    pct_lbl.setMinimumWidth(48)
    pct_lbl.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {text_color};")
    layout.addWidget(pct_lbl)
    return container


def make_dept_pill(dept: str) -> QWidget:
    """建立淡色部門標籤。"""
    container = QWidget()
    container.setStyleSheet("background: transparent;")
    layout = QHBoxLayout(container)
    layout.setContentsMargins(4, 4, 4, 4)
    layout.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

    pill = QLabel(dept)
    pill.setStyleSheet(
        f"""
        background-color: {PALETTE['indigo_soft']};
        color: {PALETTE['indigo']};
        border-radius: 8px;
        padding: 3px 9px;
        font-size: 11px;
        font-weight: 700;
        """
    )
    layout.addWidget(pill)
    return container


def clear_table(table: QTableWidget) -> None:
    """清空表格所有儲存格與內嵌 widget，避免重新查詢時殘留舊徽章。"""
    for r in range(table.rowCount()):
        for c in range(table.columnCount()):
            w = table.cellWidget(r, c)
            if w is not None:
                table.removeCellWidget(r, c)
                w.hide()
                w.deleteLater()
    table.clearContents()
    table.setRowCount(0)


def create_styled_table(headers: list[str], stretch_cols: list[int] | None = None) -> QTableWidget:
    """建立統一樣式、無格線雜訊的資料表。"""
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setAlternatingRowColors(False)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setShowGrid(False)
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(44)
    table.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    header = table.horizontalHeader()
    header.setHighlightSections(False)
    header.setMinimumSectionSize(76)
    header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    for col in range(len(headers)):
        if stretch_cols and col in stretch_cols:
            header.setSectionResizeMode(col, QHeaderView.ResizeMode.Stretch)
        else:
            header.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
    return table


def make_card_header(title: str, subtitle: str = "") -> QVBoxLayout:
    layout = QVBoxLayout()
    layout.setSpacing(2)
    t = QLabel(title)
    t.setProperty("class", "CardTitle")
    layout.addWidget(t)
    if subtitle:
        s = QLabel(subtitle)
        s.setProperty("class", "CardSubtitle")
        layout.addWidget(s)
    return layout


def bold_font(size: int = 10) -> QFont:
    f = QFont("Microsoft JhengHei UI", size)
    f.setWeight(QFont.Weight.Bold)
    return f
