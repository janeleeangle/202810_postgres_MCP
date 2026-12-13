"""自訂高解析度 QPainter 統計圖表元件（每日出勤堆疊圖、出勤健康度環形圖、部門橫條圖）。"""

from __future__ import annotations

from datetime import date
from typing import Any

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QToolTip, QWidget

from theme import PALETTE


def _make_font(size: int, bold: bool = False) -> QFont:
    font = QFont("Microsoft JhengHei UI")
    font.setPointSize(size)
    font.setWeight(QFont.Weight.Bold if bold else QFont.Weight.Normal)
    return font


class DailyAttendanceChart(QWidget):
    """每日出勤狀態堆疊長條圖（正常 / 遲到 / 漏打卡），支援滑鼠懸停提示。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._data: list[dict[str, Any]] = []
        self._bar_rects: list[tuple[QRectF, dict[str, Any]]] = []
        self._hover_idx: int = -1
        self.setMinimumHeight(250)
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_data(self, rows: list[dict[str, Any]]) -> None:
        self._data = list(rows)
        self._hover_idx = -1
        self.update()

    def mouseMoveEvent(self, event) -> None:
        pos = event.position()
        found = -1
        for idx, (rect, item) in enumerate(self._bar_rects):
            hit = rect.adjusted(-6, -12, 6, 12)
            if hit.contains(pos):
                found = idx
                d = item["work_date"]
                date_str = d.isoformat() if isinstance(d, date) else str(d)
                tip = (
                    f"{date_str}\n"
                    f"正常：{item['normal_count']} 筆\n"
                    f"遲到：{item['late_count']} 筆\n"
                    f"漏打：{item['missing_count']} 筆\n"
                    f"合計：{item['total']} 筆"
                )
                QToolTip.showText(event.globalPosition().toPoint(), tip, self)
                break
        if found != self._hover_idx:
            self._hover_idx = found
            self.update()
        if found == -1:
            QToolTip.hideText()

    def leaveEvent(self, event) -> None:
        if self._hover_idx != -1:
            self._hover_idx = -1
            self.update()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        w = self.width()
        h = self.height()

        if not self._data:
            painter.setPen(QColor(PALETTE["text_muted"]))
            painter.setFont(_make_font(11))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "尚無出勤資料")
            return

        left_pad = 36
        right_pad = 16
        top_pad = 34
        bottom_pad = 36
        chart_w = max(w - left_pad - right_pad, 40)
        chart_h = max(h - top_pad - bottom_pad, 40)

        # Legend at top-right
        legend_items = [
            ("正常", PALETTE["emerald"]),
            ("遲到", PALETTE["amber"]),
            ("漏打卡", PALETTE["rose"]),
        ]
        painter.setFont(_make_font(9))
        lx = w - right_pad
        for label, color_hex in reversed(legend_items):
            fm = painter.fontMetrics()
            tw = fm.horizontalAdvance(label)
            lx -= tw
            painter.setPen(QColor(PALETTE["text_secondary"]))
            painter.drawText(QRectF(lx, 6, tw + 4, 20), Qt.AlignmentFlag.AlignVCenter, label)
            lx -= 14
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(color_hex))
            painter.drawRoundedRect(QRectF(lx, 11, 9, 9), 3, 3)
            lx -= 16

        max_total = max(max(int(r["total"]) for r in self._data), 1)
        # Round up nicely
        y_max = max(4, ((max_total + 1) // 2) * 2)
        steps = 4

        # Grid lines and Y labels
        grid_pen = QPen(QColor("#F1F5F9"))
        grid_pen.setWidth(1)
        painter.setFont(_make_font(8))
        for i in range(steps + 1):
            val = (y_max * i) / steps
            y = top_pad + chart_h - (chart_h * i / steps)
            painter.setPen(grid_pen)
            painter.drawLine(int(left_pad), int(y), int(w - right_pad), int(y))
            painter.setPen(QColor(PALETTE["text_muted"]))
            label = str(int(round(val)))
            painter.drawText(
                QRectF(0, y - 10, left_pad - 8, 20),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                label,
            )

        count = len(self._data)
        slot_w = chart_w / count
        bar_w = min(max(slot_w * 0.56, 14.0), 42.0)

        self._bar_rects = []
        for idx, item in enumerate(self._data):
            cx = left_pad + slot_w * idx + slot_w / 2
            x = cx - bar_w / 2

            # Hover background column
            if idx == self._hover_idx:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor("#F1F5F9"))
                painter.drawRoundedRect(
                    QRectF(cx - slot_w * 0.42, top_pad - 4, slot_w * 0.84, chart_h + 8),
                    8,
                    8,
                )

            normal = int(item["normal_count"])
            late = int(item["late_count"])
            missing = int(item["missing_count"])

            segments = [
                (normal, PALETTE["emerald"]),
                (late, PALETTE["amber"]),
                (missing, PALETTE["rose"]),
            ]
            segments = [(v, c) for v, c in segments if v > 0]

            cur_y = top_pad + chart_h
            for s_idx, (val, color_hex) in enumerate(segments):
                seg_h = (val / y_max) * chart_h
                gap = 2.0 if s_idx > 0 else 0.0
                draw_h = max(seg_h - gap, 2.0)
                rect = QRectF(x, cur_y - draw_h - gap, bar_w, draw_h)

                path = QPainterPath()
                if s_idx == len(segments) - 1:
                    # Top segment gets rounded top corners
                    radius = min(6.0, draw_h / 2.0)
                    path.addRoundedRect(rect, radius, radius)
                else:
                    radius = min(3.0, draw_h / 2.0)
                    path.addRoundedRect(rect, radius, radius)

                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(color_hex))
                painter.drawPath(path)
                cur_y -= seg_h

            total_h = (int(item["total"]) / y_max) * chart_h
            self._bar_rects.append((QRectF(x, top_pad + chart_h - total_h, bar_w, total_h), item))

            # Total label above bar
            if idx == self._hover_idx or count <= 8:
                painter.setPen(QColor(PALETTE["text_primary"] if idx == self._hover_idx else PALETTE["text_secondary"]))
                painter.setFont(_make_font(8, bold=(idx == self._hover_idx)))
                painter.drawText(
                    QRectF(cx - 18, top_pad + chart_h - total_h - 18, 36, 16),
                    Qt.AlignmentFlag.AlignCenter,
                    str(item["total"]),
                )

            # X-axis date label (MM/DD)
            d = item["work_date"]
            d_label = d.strftime("%m/%d") if isinstance(d, date) else str(d)[-5:].replace("-", "/")
            painter.setPen(QColor(PALETTE["text_primary"] if idx == self._hover_idx else PALETTE["text_muted"]))
            painter.setFont(_make_font(8, bold=(idx == self._hover_idx)))
            painter.drawText(
                QRectF(cx - 26, top_pad + chart_h + 10, 52, 18),
                Qt.AlignmentFlag.AlignCenter,
                d_label,
            )


class AttendanceDonutChart(QWidget):
    """出勤健康度環形圖（正常率顯示於中央）。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._normal = 0
        self._late = 0
        self._missing = 0
        self.setMinimumHeight(250)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_data(self, normal: int, late: int, missing: int) -> None:
        self._normal = max(int(normal), 0)
        self._late = max(int(late), 0)
        self._missing = max(int(missing), 0)
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        total = self._normal + self._late + self._missing
        w = self.width()
        h = self.height()

        legend_h = 56
        avail_h = max(h - legend_h, 80)
        size = min(w - 40, avail_h - 16, 176)
        cx = w / 2
        cy = (avail_h) / 2 + 4
        thickness = max(size * 0.16, 18)
        rect = QRectF(cx - size / 2, cy - size / 2, size, size)

        if total == 0:
            pen = QPen(QColor("#E2E8F0"), thickness)
            painter.setPen(pen)
            painter.drawEllipse(rect)
            painter.setPen(QColor(PALETTE["text_muted"]))
            painter.setFont(_make_font(10))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "尚無資料")
            return

        segments = [
            ("正常", self._normal, PALETTE["emerald"]),
            ("遲到", self._late, PALETTE["amber"]),
            ("漏打卡", self._missing, PALETTE["rose"]),
        ]

        start_angle = 90 * 16
        gap_deg = 2.5 if sum(1 for _, v, _ in segments if v > 0) > 1 else 0.0
        for _, value, color_hex in segments:
            if value <= 0:
                continue
            span_deg = (value / total) * 360.0
            draw_span = max(span_deg - gap_deg, 1.0)
            pen = QPen(QColor(color_hex), thickness, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap)
            painter.setPen(pen)
            painter.drawArc(
                rect,
                int((start_angle / 16.0 - gap_deg / 2.0) * 16),
                int(-draw_span * 16),
            )
            start_angle -= int(span_deg * 16)

        # Center KPI text
        rate = (self._normal / total) * 100.0
        painter.setPen(QColor(PALETTE["text_primary"]))
        painter.setFont(_make_font(20, bold=True))
        painter.drawText(
            QRectF(cx - 56, cy - 22, 112, 30),
            Qt.AlignmentFlag.AlignCenter,
            f"{rate:.1f}%",
        )
        painter.setPen(QColor(PALETTE["text_muted"]))
        painter.setFont(_make_font(9))
        painter.drawText(
            QRectF(cx - 56, cy + 8, 112, 18),
            Qt.AlignmentFlag.AlignCenter,
            "準時出勤率",
        )

        # Legend row at bottom
        col_w = w / 3
        ly = h - legend_h + 8
        for idx, (label, value, color_hex) in enumerate(segments):
            lx = idx * col_w
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(color_hex))
            painter.drawEllipse(QRectF(lx + col_w / 2 - 26, ly + 4, 8, 8))

            painter.setPen(QColor(PALETTE["text_secondary"]))
            painter.setFont(_make_font(9))
            painter.drawText(
                QRectF(lx + col_w / 2 - 14, ly - 1, 52, 18),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                label,
            )

            pct = (value / total) * 100.0
            painter.setPen(QColor(PALETTE["text_primary"]))
            painter.setFont(_make_font(9, bold=True))
            painter.drawText(
                QRectF(lx, ly + 20, col_w, 20),
                Qt.AlignmentFlag.AlignCenter,
                f"{value} 筆 ({pct:.0f}%)",
            )


class DepartmentBarChart(QWidget):
    """各部門出勤異常（遲到＋漏打）與人數橫條圖。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._rows: list[dict[str, Any]] = []
        self.setMinimumHeight(200)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_data(self, rows: list[dict[str, Any]]) -> None:
        self._rows = list(rows)
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        if not self._rows:
            painter.setPen(QColor(PALETTE["text_muted"]))
            painter.setFont(_make_font(10))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "尚無部門統計")
            return

        w = self.width()
        h = self.height()
        count = len(self._rows)
        row_h = min(max((h - 16) / count, 34), 52)
        start_y = max((h - row_h * count) / 2, 8)
        label_w = 92
        value_w = 68
        bar_area_w = max(w - label_w - value_w - 20, 40)

        max_punch = max(max(int(r["punch_count"]) for r in self._rows), 1)

        for idx, r in enumerate(self._rows):
            y = start_y + idx * row_h
            dept = str(r["dept"])
            punches = int(r["punch_count"])
            late = int(r["late_count"])
            missing = int(r["missing_count"])
            normal = max(punches - late - missing, 0)

            painter.setPen(QColor(PALETTE["text_primary"]))
            painter.setFont(_make_font(10, bold=True))
            painter.drawText(
                QRectF(0, y, label_w, row_h - 6),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                dept,
            )

            bar_y = y + (row_h - 6 - 14) / 2
            bar_x = label_w + 6

            # Track background
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#F1F5F9"))
            painter.drawRoundedRect(QRectF(bar_x, bar_y, bar_area_w, 14), 7, 7)

            # Stacked segments
            cur_x = bar_x
            for val, color_hex in [
                (normal, PALETTE["indigo"]),
                (late, PALETTE["amber"]),
                (missing, PALETTE["rose"]),
            ]:
                if val <= 0:
                    continue
                seg_w = (val / max_punch) * bar_area_w
                painter.setBrush(QColor(color_hex))
                painter.drawRoundedRect(QRectF(cur_x, bar_y, max(seg_w, 4), 14), 5, 5)
                cur_x += seg_w

            painter.setPen(QColor(PALETTE["text_secondary"]))
            painter.setFont(_make_font(9))
            painter.drawText(
                QRectF(bar_x + bar_area_w + 10, y, value_w, row_h - 6),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                f"{punches} 筆",
            )
