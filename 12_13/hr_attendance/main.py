"""PulseHR — 人資出勤分析平台（PySide6 + PostgreSQL）。

執行方式（於專案根目錄）：
    uv run 12_13/hr_attendance/main.py
"""

from __future__ import annotations

import sys
from datetime import time
from pathlib import Path
from typing import Any

# 確保可直接以 `uv run 12_13/hr_attendance/main.py` 執行
APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from PySide6.QtCore import QSize, Qt, QTime
from PySide6.QtGui import QColor, QFont, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

from charts import AttendanceDonutChart, DailyAttendanceChart, DepartmentBarChart
from components import (
    CardFrame,
    EmployeeAvatar,
    KpiCard,
    clear_table,
    create_styled_table,
    make_card_header,
    make_dept_pill,
    make_employee_cell,
    make_rate_bar_cell,
    make_status_pill,
    style_primary_button,
)
from db import (
    AttendanceDBError,
    AttendanceRepository,
    DuplicateEmployeeError,
    ValidationError,
    format_date,
    format_time,
    get_connection_info,
)
from theme import APP_STYLESHEET, PALETTE


def _text_item(text: str, bold: bool = False, color: str | None = None, align: Qt.AlignmentFlag | None = None) -> QTableWidgetItem:
    item = QTableWidgetItem(text)
    if bold:
        f = item.font()
        f.setBold(True)
        item.setFont(f)
    if color:
        item.setForeground(QColor(color))
    if align is not None:
        item.setTextAlignment(int(align | Qt.AlignmentFlag.AlignVCenter))
    return item


class PunchEditDialog(QDialog):
    """補登或修正單筆打卡時間對話框。"""

    def __init__(self, record: dict[str, Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"補登打卡 — {record['name']} ({format_date(record['work_date'])})")
        self.setMinimumWidth(380)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        title = QLabel(f"{record['emp_id']} {record['name']} · {record['dept']}")
        title.setStyleSheet(f"font-size: 16px; font-weight: 800; color: {PALETTE['text_primary']};")
        layout.addWidget(title)

        sub = QLabel(f"打卡日期：{format_date(record['work_date'])}　（資料庫將驗證下班晚於上班）")
        sub.setStyleSheet(f"font-size: 12px; color: {PALETTE['text_secondary']};")
        layout.addWidget(sub)

        form = QFormLayout()
        form.setSpacing(12)

        in_row = QHBoxLayout()
        self.in_enabled = QCheckBox("有上班打卡")
        self.in_time = QTimeEdit()
        self.in_time.setDisplayFormat("HH:mm:ss")
        if isinstance(record["clock_in"], time):
            self.in_enabled.setChecked(True)
            self.in_time.setTime(QTime(record["clock_in"].hour, record["clock_in"].minute, record["clock_in"].second))
        else:
            self.in_enabled.setChecked(True)
            self.in_time.setTime(QTime(8, 55, 0))
        self.in_enabled.toggled.connect(self.in_time.setEnabled)
        in_row.addWidget(self.in_enabled)
        in_row.addWidget(self.in_time, 1)
        form.addRow("上班時間", in_row)

        out_row = QHBoxLayout()
        self.out_enabled = QCheckBox("有下班打卡")
        self.out_time = QTimeEdit()
        self.out_time.setDisplayFormat("HH:mm:ss")
        if isinstance(record["clock_out"], time):
            self.out_enabled.setChecked(True)
            self.out_time.setTime(QTime(record["clock_out"].hour, record["clock_out"].minute, record["clock_out"].second))
        else:
            self.out_enabled.setChecked(True)
            self.out_time.setTime(QTime(18, 0, 0))
        self.out_enabled.toggled.connect(self.out_time.setEnabled)
        out_row.addWidget(self.out_enabled)
        out_row.addWidget(self.out_time, 1)
        form.addRow("下班時間", out_row)

        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        save_btn = buttons.button(QDialogButtonBox.StandardButton.Save)
        save_btn.setText("儲存補登")
        save_btn.setProperty("class", "PrimaryButton")
        cancel_btn = buttons.button(QDialogButtonBox.StandardButton.Cancel)
        cancel_btn.setText("取消")
        cancel_btn.setProperty("class", "SecondaryButton")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_times(self) -> tuple[time | None, time | None]:
        ci = None
        if self.in_enabled.isChecked():
            qt = self.in_time.time()
            ci = time(qt.hour(), qt.minute(), qt.second())
        co = None
        if self.out_enabled.isChecked():
            qt = self.out_time.time()
            co = time(qt.hour(), qt.minute(), qt.second())
        return ci, co


class OverviewPage(QWidget):
    """總覽儀表板：KPI、每日堆疊圖、出勤健康度環形圖、部門橫條圖、最新異常。"""

    def __init__(self, repo: AttendanceRepository, on_navigate) -> None:
        super().__init__()
        self.repo = repo
        self.on_navigate = on_navigate

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("background: transparent;")

        content = QWidget()
        content.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 6, 12)
        layout.setSpacing(18)

        # KPI Row
        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(16)
        self.kpi_emp = KpiCard("在職員工數", "0", "跨 0 個部門", PALETTE["indigo"], PALETTE["indigo_soft"], "👥")
        self.kpi_punch = KpiCard("累積打卡筆數", "0", "資料期間 —", PALETTE["sky"], PALETTE["sky_soft"], "📊")
        self.kpi_late = KpiCard("遲到紀錄", "0", "上班晚於 09:00", PALETTE["amber"], PALETTE["amber_soft"], "⏰")
        self.kpi_missing = KpiCard("漏打卡紀錄", "0", "尚未打卡員工 0 人", PALETTE["rose"], PALETTE["rose_soft"], "⚠")
        kpi_grid.addWidget(self.kpi_emp, 0, 0)
        kpi_grid.addWidget(self.kpi_punch, 0, 1)
        kpi_grid.addWidget(self.kpi_late, 0, 2)
        kpi_grid.addWidget(self.kpi_missing, 0, 3)
        layout.addLayout(kpi_grid)

        # Charts Row
        charts_row = QHBoxLayout()
        charts_row.setSpacing(16)

        daily_card = CardFrame()
        daily_l = QVBoxLayout(daily_card)
        daily_l.setContentsMargins(20, 18, 20, 16)
        daily_l.addLayout(make_card_header("每日出勤狀態分布", "依日期檢視正常、遲到與漏打卡筆數（滑鼠移至長條查看明細）"))
        self.daily_chart = DailyAttendanceChart()
        daily_l.addWidget(self.daily_chart, 1)
        charts_row.addWidget(daily_card, 3)

        donut_card = CardFrame()
        donut_l = QVBoxLayout(donut_card)
        donut_l.setContentsMargins(20, 18, 20, 16)
        donut_l.addLayout(make_card_header("整體出勤健康度", "準時出勤率與異常占比"))
        self.donut_chart = AttendanceDonutChart()
        donut_l.addWidget(self.donut_chart, 1)
        charts_row.addWidget(donut_card, 2)

        layout.addLayout(charts_row)

        # Bottom Row: Department Bar + Recent Alerts
        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(16)

        dept_card = CardFrame()
        dept_l = QVBoxLayout(dept_card)
        dept_l.setContentsMargins(20, 18, 20, 16)
        dept_l.addLayout(make_card_header("各部門打卡量與異常分布", "藍：正常　黃：遲到　紅：漏打卡"))
        self.dept_chart = DepartmentBarChart()
        dept_l.addWidget(self.dept_chart, 1)
        bottom_row.addWidget(dept_card, 2)

        alert_card = CardFrame()
        alert_l = QVBoxLayout(alert_card)
        alert_l.setContentsMargins(20, 18, 20, 16)
        header_row = QHBoxLayout()
        header_row.addLayout(make_card_header("最新異常警示", "遲到與忘記打卡的近期紀錄"))
        header_row.addStretch()
        view_btn = QPushButton("查看全部漏打 →")
        view_btn.setProperty("class", "ChipButton")
        view_btn.clicked.connect(lambda: self.on_navigate(4))
        header_row.addWidget(view_btn)
        alert_l.addLayout(header_row)

        self.alert_table = create_styled_table(
            ["日期", "姓名", "部門", "上班", "下班", "狀態"],
            stretch_cols=[2],
        )
        self.alert_table.setMinimumHeight(210)
        alert_l.addWidget(self.alert_table, 1)
        bottom_row.addWidget(alert_card, 3)

        layout.addLayout(bottom_row)
        layout.addStretch()

        scroll.setWidget(content)
        outer.addWidget(scroll)

    def refresh(self) -> None:
        summary = self.repo.get_dashboard_summary()
        daily = self.repo.get_daily_stats()
        depts = self.repo.get_department_stats()
        alerts = self.repo.get_recent_alerts(limit=7)

        self.kpi_emp.set_value(str(summary["total_employees"]), f"橫跨 {summary['total_departments']} 個部門")
        period = f"{format_date(summary['min_date'])} ～ {format_date(summary['max_date'])}"
        self.kpi_punch.set_value(str(summary["total_punches"]), period)
        total = max(int(summary["total_punches"]), 1)
        late_pct = (int(summary["late_count"]) / total) * 100
        self.kpi_late.set_value(str(summary["late_count"]), f"占總打卡 {late_pct:.1f}%（09:00 整不算遲到）")
        self.kpi_missing.set_value(
            str(summary["missing_count"]),
            f"尚未打卡員工：{summary['never_punched_count']} 人",
        )

        self.daily_chart.set_data(daily)
        self.donut_chart.set_data(summary["normal_count"], summary["late_count"], summary["missing_count"])
        self.dept_chart.set_data(depts)

        clear_table(self.alert_table)
        self.alert_table.setRowCount(len(alerts))
        for row_idx, r in enumerate(alerts):
            self.alert_table.setItem(row_idx, 0, _text_item(format_date(r["work_date"])))
            self.alert_table.setItem(row_idx, 1, _text_item(r["name"], bold=True))
            self.alert_table.setCellWidget(row_idx, 2, make_dept_pill(r["dept"]))
            self.alert_table.setItem(row_idx, 3, _text_item(format_time(r["clock_in"])))
            self.alert_table.setItem(row_idx, 4, _text_item(format_time(r["clock_out"])))
            self.alert_table.setCellWidget(row_idx, 5, make_status_pill(r["status"]))


class StatisticsPage(QWidget):
    """統計報表：一進入即顯示精美的部門與員工出勤彙總統計表。"""

    def __init__(self, repo: AttendanceRepository) -> None:
        super().__init__()
        self.repo = repo

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("background: transparent;")

        content = QWidget()
        content.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 6, 12)
        layout.setSpacing(18)

        # KPI Strip
        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(16)
        self.kpi_punches = KpiCard("總打卡筆數", "0", "含所有出勤狀態紀錄", PALETTE["indigo"], PALETTE["indigo_soft"], "📋")
        self.kpi_rate = KpiCard("整體準時出勤率", "0.0%", "正常 ÷ 總打卡筆數", PALETTE["emerald"], PALETTE["emerald_soft"], "✓")
        self.kpi_late_min = KpiCard("累積遲到總分鐘", "0 分", "上班晚於 09:00 加總", PALETTE["amber"], PALETTE["amber_soft"], "⏱")
        self.kpi_avg_hours = KpiCard("平均每日工時", "0.00 小時", "依完整上下班紀錄計算", PALETTE["sky"], PALETTE["sky_soft"], "⌛")
        kpi_grid.addWidget(self.kpi_punches, 0, 0)
        kpi_grid.addWidget(self.kpi_rate, 0, 1)
        kpi_grid.addWidget(self.kpi_late_min, 0, 2)
        kpi_grid.addWidget(self.kpi_avg_hours, 0, 3)
        layout.addLayout(kpi_grid)

        # Department Summary Table Card
        dept_card = CardFrame()
        dl = QVBoxLayout(dept_card)
        dl.setContentsMargins(20, 18, 20, 18)
        dl.setSpacing(10)
        dl.addLayout(make_card_header("部門出勤彙總統計表", "即時彙總各部門人數、出勤分布、遲到總分鐘數與準時率（含全公司合計）"))

        self.dept_table = create_styled_table(
            ["部門", "人數", "總打卡", "正常", "遲到", "漏打", "遲到(分)", "平均工時", "準時率"],
            stretch_cols=[0, 8],
        )
        self.dept_table.setMinimumHeight(290)
        self.dept_table.verticalHeader().setDefaultSectionSize(46)
        dl.addWidget(self.dept_table)
        layout.addWidget(dept_card)

        # Employee Summary Table Card
        emp_card = CardFrame()
        el = QVBoxLayout(emp_card)
        el.setContentsMargins(20, 18, 20, 18)
        el.setSpacing(10)
        el.addLayout(make_card_header("員工個人出勤統計表", "逐一列出每位員工之打卡次數、異常統計、總遲到分鐘與個人準時率"))

        self.emp_table = create_styled_table(
            ["員工", "部門", "職稱", "總打卡", "正常", "遲到", "漏打", "遲到(分)", "平均工時", "準時率"],
            stretch_cols=[2],
        )
        self.emp_table.setColumnWidth(0, 130)
        self.emp_table.setColumnWidth(1, 118)
        self.emp_table.setColumnWidth(9, 146)
        self.emp_table.setMinimumHeight(345)
        self.emp_table.verticalHeader().setDefaultSectionSize(48)
        el.addWidget(self.emp_table)
        layout.addWidget(emp_card)

        layout.addStretch()
        scroll.setWidget(content)
        outer.addWidget(scroll)

    def refresh(self) -> None:
        overview = self.repo.get_statistics_overview()
        dept_rows = self.repo.get_department_summary_table()
        emp_rows = self.repo.get_employee_summary_table()

        total_p = int(overview["total_punches"])
        normal_p = int(overview["normal_count"])
        overall_rate = (normal_p / total_p * 100.0) if total_p > 0 else 0.0

        self.kpi_punches.set_value(str(total_p), f"正常 {normal_p} ｜ 遲到 {overview['late_count']} ｜ 漏打 {overview['missing_count']}")
        self.kpi_rate.set_value(f"{overall_rate:.1f}%", "全公司準時打卡占比")
        self.kpi_late_min.set_value(f"{overview['total_late_minutes']} 分", "所有遲到分鐘數加總")
        self.kpi_avg_hours.set_value(f"{overview['avg_work_hours']:.2f} 小時", "依完整上下班紀錄平均")

        # Department Table + Total Summary Row
        clear_table(self.dept_table)
        self.dept_table.setRowCount(len(dept_rows) + (1 if dept_rows else 0))
        sum_emp = 0
        for idx, r in enumerate(dept_rows):
            tp = int(r["total_punches"])
            np = int(r["normal_count"])
            lp = int(r["late_count"])
            mp = int(r["missing_count"])
            lm = int(r["total_late_minutes"])
            sum_emp += int(r["emp_count"])
            rate = (np / tp * 100.0) if tp > 0 else 0.0

            self.dept_table.setCellWidget(idx, 0, make_dept_pill(r["dept"]))
            self.dept_table.setItem(idx, 1, _text_item(f"{r['emp_count']} 人", align=Qt.AlignmentFlag.AlignCenter))
            self.dept_table.setItem(idx, 2, _text_item(f"{tp} 筆", bold=True, align=Qt.AlignmentFlag.AlignCenter))
            self.dept_table.setItem(idx, 3, _text_item(str(np), bold=True, color=PALETTE["emerald_dark"], align=Qt.AlignmentFlag.AlignCenter))
            self.dept_table.setItem(idx, 4, _text_item(str(lp), bold=(lp > 0), color=PALETTE["amber_dark"] if lp > 0 else PALETTE["text_muted"], align=Qt.AlignmentFlag.AlignCenter))
            self.dept_table.setItem(idx, 5, _text_item(str(mp), bold=(mp > 0), color=PALETTE["rose_dark"] if mp > 0 else PALETTE["text_muted"], align=Qt.AlignmentFlag.AlignCenter))
            self.dept_table.setItem(idx, 6, _text_item(f"{lm} 分" if lm > 0 else "—", bold=(lm > 0), color=PALETTE["rose_dark"] if lm > 0 else PALETTE["text_muted"], align=Qt.AlignmentFlag.AlignCenter))
            self.dept_table.setItem(idx, 7, _text_item(f"{r['avg_work_hours']:.2f} h" if tp > 0 else "—", align=Qt.AlignmentFlag.AlignCenter))
            self.dept_table.setCellWidget(idx, 8, make_rate_bar_cell(rate, has_data=(tp > 0)))

        if dept_rows:
            tr = len(dept_rows)
            bg_total = QColor(PALETTE["indigo_soft"])
            total_cells = [
                ("全公司合計", True, PALETTE["indigo"], Qt.AlignmentFlag.AlignLeft),
                (f"{sum_emp} 人", True, PALETTE["indigo"], Qt.AlignmentFlag.AlignCenter),
                (f"{total_p} 筆", True, PALETTE["indigo"], Qt.AlignmentFlag.AlignCenter),
                (str(normal_p), True, PALETTE["emerald_dark"], Qt.AlignmentFlag.AlignCenter),
                (str(overview["late_count"]), True, PALETTE["amber_dark"], Qt.AlignmentFlag.AlignCenter),
                (str(overview["missing_count"]), True, PALETTE["rose_dark"], Qt.AlignmentFlag.AlignCenter),
                (f"{overview['total_late_minutes']} 分", True, PALETTE["rose_dark"], Qt.AlignmentFlag.AlignCenter),
                (f"{overview['avg_work_hours']:.2f} h", True, PALETTE["indigo"], Qt.AlignmentFlag.AlignCenter),
            ]
            for c_idx, (txt, bld, col, aln) in enumerate(total_cells):
                item = _text_item(txt, bold=bld, color=col, align=aln)
                item.setBackground(bg_total)
                self.dept_table.setItem(tr, c_idx, item)
            rate_wrap = make_rate_bar_cell(overall_rate, has_data=(total_p > 0))
            rate_wrap.setStyleSheet(f"background-color: {PALETTE['indigo_soft']};")
            self.dept_table.setCellWidget(tr, 8, rate_wrap)

        # Employee Summary Table
        clear_table(self.emp_table)
        self.emp_table.setRowCount(len(emp_rows))
        for idx, r in enumerate(emp_rows):
            tp = int(r["total_punches"])
            np = int(r["normal_count"])
            lp = int(r["late_count"])
            mp = int(r["missing_count"])
            lm = int(r["total_late_minutes"])
            rate = (np / tp * 100.0) if tp > 0 else 0.0

            self.emp_table.setCellWidget(idx, 0, make_employee_cell(r["emp_id"], r["name"]))
            self.emp_table.setCellWidget(idx, 1, make_dept_pill(r["dept"]))
            self.emp_table.setItem(idx, 2, _text_item(r["title"], color=PALETTE["text_secondary"]))
            self.emp_table.setItem(idx, 3, _text_item(f"{tp} 筆", bold=True, align=Qt.AlignmentFlag.AlignCenter))
            self.emp_table.setItem(idx, 4, _text_item(str(np), bold=True, color=PALETTE["emerald_dark"], align=Qt.AlignmentFlag.AlignCenter))
            self.emp_table.setItem(idx, 5, _text_item(str(lp), bold=(lp > 0), color=PALETTE["amber_dark"] if lp > 0 else PALETTE["text_muted"], align=Qt.AlignmentFlag.AlignCenter))
            self.emp_table.setItem(idx, 6, _text_item(str(mp), bold=(mp > 0), color=PALETTE["rose_dark"] if mp > 0 else PALETTE["text_muted"], align=Qt.AlignmentFlag.AlignCenter))
            self.emp_table.setItem(idx, 7, _text_item(f"{lm} 分" if lm > 0 else "—", bold=(lm > 0), color=PALETTE["rose_dark"] if lm > 0 else PALETTE["text_muted"], align=Qt.AlignmentFlag.AlignCenter))
            self.emp_table.setItem(idx, 8, _text_item(f"{r['avg_work_hours']:.2f} h" if tp > 0 else "—", align=Qt.AlignmentFlag.AlignCenter))
            self.emp_table.setCellWidget(idx, 9, make_rate_bar_cell(rate, has_data=(tp > 0)))


class SearchAttendancePage(QWidget):
    """S1：輸入員工姓名，查看打卡明細與所屬部門，日期由早到晚排序。"""

    def __init__(self, repo: AttendanceRepository) -> None:
        super().__init__()
        self.repo = repo

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        # Search toolbar card
        filter_card = CardFrame()
        fl = QVBoxLayout(filter_card)
        fl.setContentsMargins(20, 16, 20, 16)
        fl.setSpacing(12)

        top_row = QHBoxLayout()
        top_row.setSpacing(12)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("輸入員工姓名或工號（例如：林志明、E02）")
        self.search_input.setMinimumHeight(40)
        self.search_input.returnPressed.connect(self.run_search)
        self.search_input.textChanged.connect(self.run_search)
        top_row.addWidget(self.search_input, 1)

        search_btn = QPushButton("查詢")
        style_primary_button(search_btn)
        search_btn.setMinimumHeight(40)
        search_btn.clicked.connect(self.run_search)
        top_row.addWidget(search_btn)

        clear_btn = QPushButton("顯示全部")
        clear_btn.setProperty("class", "SecondaryButton")
        clear_btn.setMinimumHeight(40)
        clear_btn.clicked.connect(lambda: self.search_input.setText(""))
        top_row.addWidget(clear_btn)
        fl.addLayout(top_row)

        self.chips_row = QHBoxLayout()
        self.chips_row.setSpacing(8)
        fl.addLayout(self.chips_row)
        layout.addWidget(filter_card)

        # Matched Employee Summary Banner
        self.summary_card = CardFrame(subtle=True)
        sl = QHBoxLayout(self.summary_card)
        sl.setContentsMargins(20, 14, 20, 14)
        sl.setSpacing(14)

        self.emp_avatar = EmployeeAvatar("全", 46)
        sl.addWidget(self.emp_avatar)

        info_col = QVBoxLayout()
        info_col.setSpacing(2)
        self.emp_title_lbl = QLabel("全部員工打卡明細")
        self.emp_title_lbl.setStyleSheet("font-size: 16px; font-weight: 800;")
        self.emp_meta_lbl = QLabel("日期由早到晚排序，每筆皆顯示所屬部門")
        self.emp_meta_lbl.setStyleSheet(f"font-size: 12px; color: {PALETTE['text_secondary']};")
        info_col.addWidget(self.emp_title_lbl)
        info_col.addWidget(self.emp_meta_lbl)
        sl.addLayout(info_col)
        sl.addStretch()

        self.stat_badge_lbl = QLabel("共 0 筆紀錄")
        self.stat_badge_lbl.setStyleSheet(
            f"""
            background-color: {PALETTE['indigo_soft']};
            color: {PALETTE['indigo']};
            border-radius: 12px;
            padding: 6px 14px;
            font-size: 12px;
            font-weight: 700;
            """
        )
        sl.addWidget(self.stat_badge_lbl)
        layout.addWidget(self.summary_card)

        # Table card
        table_card = CardFrame()
        tl = QVBoxLayout(table_card)
        tl.setContentsMargins(16, 16, 16, 16)
        self.table = create_styled_table(
            ["日期", "工號", "姓名", "所屬部門", "職稱", "上班打卡", "下班打卡", "遲到(分)", "狀態"],
            stretch_cols=[3, 4],
        )
        tl.addWidget(self.table, 1)
        layout.addWidget(table_card, 1)

    def refresh(self) -> None:
        # Rebuild employee quick chips
        while self.chips_row.count():
            item = self.chips_row.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        tip = QLabel("快速選擇：")
        tip.setStyleSheet(f"font-size: 12px; color: {PALETTE['text_muted']}; font-weight: 600;")
        self.chips_row.addWidget(tip)

        employees = self.repo.get_all_employees()
        for emp in employees:
            btn = QPushButton(f"{emp['name']}")
            btn.setProperty("class", "ChipButton")
            btn.clicked.connect(lambda _checked=False, n=emp["name"]: self.search_input.setText(n))
            self.chips_row.addWidget(btn)
        self.chips_row.addStretch()

        self.run_search()

    def run_search(self) -> None:
        kw = self.search_input.text().strip()
        try:
            rows = self.repo.search_employee_attendance(kw)
        except AttendanceDBError as exc:
            QMessageBox.critical(self, "查詢失敗", str(exc))
            return

        unique_emps = {(r["emp_id"], r["name"], r["dept"], r["title"]) for r in rows}
        late_cnt = sum(1 for r in rows if r["status"] == "遲到")
        miss_cnt = sum(1 for r in rows if r["status"] in ("漏打上班", "漏打下班", "全漏打"))

        if len(unique_emps) == 1:
            eid, ename, edept, etitle = next(iter(unique_emps))
            self.emp_avatar.set_name(ename)
            self.emp_title_lbl.setText(f"{ename}（{eid}）")
            self.emp_meta_lbl.setText(f"{edept} · {etitle}　｜　遲到 {late_cnt} 筆　｜　漏打 {miss_cnt} 筆")
        else:
            self.emp_avatar.set_name("全")
            self.emp_title_lbl.setText(f"查詢結果：{kw or '全部員工'}")
            self.emp_meta_lbl.setText(
                f"涵蓋 {len(unique_emps)} 位員工　｜　遲到 {late_cnt} 筆　｜　漏打 {miss_cnt} 筆（日期由早到晚排序）"
            )
        self.stat_badge_lbl.setText(f"共 {len(rows)} 筆紀錄")

        clear_table(self.table)
        self.table.setRowCount(len(rows))
        for idx, r in enumerate(rows):
            self.table.setItem(idx, 0, _text_item(format_date(r["work_date"]), bold=True))
            self.table.setItem(idx, 1, _text_item(r["emp_id"], color=PALETTE["text_secondary"]))
            self.table.setItem(idx, 2, _text_item(r["name"], bold=True))
            self.table.setCellWidget(idx, 3, make_dept_pill(r["dept"]))
            self.table.setItem(idx, 4, _text_item(r["title"], color=PALETTE["text_secondary"]))
            self.table.setItem(idx, 5, _text_item(format_time(r["clock_in"])))
            self.table.setItem(idx, 6, _text_item(format_time(r["clock_out"])))
            late_min = int(r["late_minutes"])
            self.table.setItem(
                idx,
                7,
                _text_item(
                    f"+{late_min}" if late_min > 0 else "—",
                    bold=(late_min > 0),
                    color=PALETTE["amber_dark"] if late_min > 0 else PALETTE["text_muted"],
                ),
            )
            self.table.setCellWidget(idx, 8, make_status_pill(r["status"]))


class LateListPage(QWidget):
    """S2：遲到名單（上班打卡晚於 09:00:00；09:00 整不算遲到）。"""

    def __init__(self, repo: AttendanceRepository) -> None:
        super().__init__()
        self.repo = repo

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(16)
        self.kpi_total = KpiCard("遲到總人次", "0", "條件：上班打卡 > 09:00:00", PALETTE["amber"], PALETTE["amber_soft"], "⏰")
        self.kpi_max = KpiCard("最長遲到分鐘", "0 分", "單筆最高遲到時間", PALETTE["rose"], PALETTE["rose_soft"], "🔥")
        self.kpi_emp = KpiCard("涉及員工數", "0 人", "09:00:00 整不列入遲到", PALETTE["indigo"], PALETTE["indigo_soft"], "👤")
        kpi_row.addWidget(self.kpi_total)
        kpi_row.addWidget(self.kpi_max)
        kpi_row.addWidget(self.kpi_emp)
        layout.addLayout(kpi_row)

        table_card = CardFrame()
        tl = QVBoxLayout(table_card)
        tl.setContentsMargins(20, 18, 20, 18)
        tl.addLayout(make_card_header("遲到明細名單", "所有上班打卡時間嚴格晚於 09:00:00 的紀錄"))
        self.table = create_styled_table(
            ["日期", "工號", "姓名", "所屬部門", "職稱", "上班打卡", "遲到分鐘", "下班打卡", "狀態"],
            stretch_cols=[3, 4],
        )
        tl.addWidget(self.table, 1)
        layout.addWidget(table_card, 1)

    def refresh(self) -> None:
        rows = self.repo.get_late_records()
        max_min = max((int(r["late_minutes"]) for r in rows), default=0)
        emp_count = len({r["emp_id"] for r in rows})
        self.kpi_total.set_value(str(len(rows)))
        self.kpi_max.set_value(f"{max_min} 分")
        self.kpi_emp.set_value(f"{emp_count} 人")

        clear_table(self.table)
        self.table.setRowCount(len(rows))
        for idx, r in enumerate(rows):
            self.table.setItem(idx, 0, _text_item(format_date(r["work_date"]), bold=True))
            self.table.setItem(idx, 1, _text_item(r["emp_id"], color=PALETTE["text_secondary"]))
            self.table.setItem(idx, 2, _text_item(r["name"], bold=True))
            self.table.setCellWidget(idx, 3, make_dept_pill(r["dept"]))
            self.table.setItem(idx, 4, _text_item(r["title"], color=PALETTE["text_secondary"]))
            self.table.setItem(idx, 5, _text_item(format_time(r["clock_in"]), bold=True, color=PALETTE["amber_dark"]))
            self.table.setItem(idx, 6, _text_item(f"{r['late_minutes']} 分鐘", bold=True, color=PALETTE["rose_dark"]))
            self.table.setItem(idx, 7, _text_item(format_time(r["clock_out"])))
            self.table.setCellWidget(idx, 8, make_status_pill("遲到"))


class MissingPunchPage(QWidget):
    """S3：忘記打卡紀錄，支援直接點擊「補登」寫回 PostgreSQL。"""

    def __init__(self, repo: AttendanceRepository, on_data_changed) -> None:
        super().__init__()
        self.repo = repo
        self.on_data_changed = on_data_changed

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(16)
        self.kpi_total = KpiCard("缺漏打卡總數", "0", "上班或下班打卡為空白", PALETTE["rose"], PALETTE["rose_soft"], "⚠")
        self.kpi_in = KpiCard("漏打上班卡", "0", "需提醒補登上班時間", PALETTE["amber"], PALETTE["amber_soft"], "🌅")
        self.kpi_out = KpiCard("漏打下班卡", "0", "需提醒補登下班時間", PALETTE["indigo"], PALETTE["indigo_soft"], "🌙")
        kpi_row.addWidget(self.kpi_total)
        kpi_row.addWidget(self.kpi_in)
        kpi_row.addWidget(self.kpi_out)
        layout.addLayout(kpi_row)

        table_card = CardFrame()
        tl = QVBoxLayout(table_card)
        tl.setContentsMargins(20, 18, 20, 18)
        tl.addLayout(make_card_header("待補登打卡清單", "點擊右側「補登」即可直接修正，系統會驗證下班時間必須晚於上班時間"))
        self.table = create_styled_table(
            ["日期", "工號", "姓名", "所屬部門", "上班打卡", "下班打卡", "異常類型", "操作"],
            stretch_cols=[3],
        )
        tl.addWidget(self.table, 1)
        layout.addWidget(table_card, 1)

    def refresh(self) -> None:
        rows = self.repo.get_missing_punch_records()
        miss_in = sum(1 for r in rows if r["clock_in"] is None)
        miss_out = sum(1 for r in rows if r["clock_out"] is None)
        self.kpi_total.set_value(str(len(rows)))
        self.kpi_in.set_value(str(miss_in))
        self.kpi_out.set_value(str(miss_out))

        clear_table(self.table)
        self.table.setRowCount(len(rows))
        for idx, r in enumerate(rows):
            self.table.setItem(idx, 0, _text_item(format_date(r["work_date"]), bold=True))
            self.table.setItem(idx, 1, _text_item(r["emp_id"], color=PALETTE["text_secondary"]))
            self.table.setItem(idx, 2, _text_item(r["name"], bold=True))
            self.table.setCellWidget(idx, 3, make_dept_pill(r["dept"]))
            self.table.setItem(
                idx,
                4,
                _text_item(
                    format_time(r["clock_in"]),
                    bold=(r["clock_in"] is None),
                    color=PALETTE["rose_dark"] if r["clock_in"] is None else PALETTE["text_primary"],
                ),
            )
            self.table.setItem(
                idx,
                5,
                _text_item(
                    format_time(r["clock_out"]),
                    bold=(r["clock_out"] is None),
                    color=PALETTE["rose_dark"] if r["clock_out"] is None else PALETTE["text_primary"],
                ),
            )
            self.table.setCellWidget(idx, 6, make_status_pill(r["missing_type"]))

            btn_wrap = QWidget()
            btn_wrap.setStyleSheet("background: transparent;")
            bl = QHBoxLayout(btn_wrap)
            bl.setContentsMargins(4, 4, 4, 4)
            bl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            fix_btn = QPushButton("補登")
            fix_btn.setProperty("class", "ChipButton")
            fix_btn.clicked.connect(lambda _checked=False, rec=r: self._open_edit_dialog(rec))
            bl.addWidget(fix_btn)
            self.table.setCellWidget(idx, 7, btn_wrap)

    def _open_edit_dialog(self, record: dict[str, Any]) -> None:
        dlg = PunchEditDialog(record, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        ci, co = dlg.get_times()
        try:
            self.repo.update_punch_times(record["record_id"], ci, co)
        except AttendanceDBError as exc:
            QMessageBox.warning(self, "無法儲存", str(exc))
            return
        QMessageBox.information(
            self,
            "補登成功",
            f"已更新 {record['name']}（{format_date(record['work_date'])}）的打卡時間。",
        )
        self.on_data_changed()


class DepartmentTransferPage(QWidget):
    """S4：員工調部門只需修改一次員工主檔，所有歷史打卡紀錄立即同步顯示新部門。"""

    def __init__(self, repo: AttendanceRepository, on_data_changed) -> None:
        super().__init__()
        self.repo = repo
        self.on_data_changed = on_data_changed
        self._employees: list[dict[str, Any]] = []

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        # Left form card
        left_card = CardFrame()
        left_card.setMinimumWidth(340)
        left_card.setMaximumWidth(390)
        ll = QVBoxLayout(left_card)
        ll.setContentsMargins(22, 22, 22, 22)
        ll.setSpacing(16)

        ll.addLayout(make_card_header("調動員工部門", "僅更新「員工主檔」一次，歷史打卡報表自動同步"))

        # Selected employee preview
        preview = CardFrame(subtle=True)
        pl = QHBoxLayout(preview)
        pl.setContentsMargins(14, 12, 14, 12)
        pl.setSpacing(12)
        self.preview_avatar = EmployeeAvatar("?", 46)
        pl.addWidget(self.preview_avatar)
        pinfo = QVBoxLayout()
        pinfo.setSpacing(2)
        self.preview_name = QLabel("請選擇員工")
        self.preview_name.setStyleSheet("font-size: 15px; font-weight: 800;")
        self.preview_dept = QLabel("—")
        self.preview_dept.setStyleSheet(f"font-size: 12px; color: {PALETTE['text_secondary']};")
        pinfo.addWidget(self.preview_name)
        pinfo.addWidget(self.preview_dept)
        pl.addLayout(pinfo)
        pl.addStretch()
        ll.addWidget(preview)

        form = QFormLayout()
        form.setSpacing(12)
        self.emp_combo = QComboBox()
        self.emp_combo.currentIndexChanged.connect(self._on_employee_selected)
        form.addRow("選擇員工", self.emp_combo)

        self.dept_combo = QComboBox()
        self.dept_combo.setEditable(True)
        form.addRow("調至新部門", self.dept_combo)
        ll.addLayout(form)

        note = QLabel("💡 正規化優勢：資料表以「員工編號」外來鍵關聯，無需逐筆修改打卡紀錄，避免前後矛盾。")
        note.setWordWrap(True)
        note.setStyleSheet(
            f"""
            background-color: {PALETTE['indigo_soft']};
            color: {PALETTE['indigo']};
            border-radius: 10px;
            padding: 10px 12px;
            font-size: 12px;
            """
        )
        ll.addWidget(note)

        self.transfer_btn = QPushButton("確認調動部門")
        style_primary_button(self.transfer_btn)
        self.transfer_btn.setMinimumHeight(42)
        self.transfer_btn.clicked.connect(self._apply_transfer)
        ll.addWidget(self.transfer_btn)
        ll.addStretch()
        layout.addWidget(left_card)

        # Right table showing live joined attendance records
        right_card = CardFrame()
        rl = QVBoxLayout(right_card)
        rl.setContentsMargins(20, 18, 20, 18)
        self.history_header_lbl = QLabel("該員工所有打卡紀錄（即時 JOIN 員工主檔）")
        self.history_header_lbl.setProperty("class", "CardTitle")
        self.history_sub_lbl = QLabel("調動完成後，以下所有紀錄的部門會同步更新")
        self.history_sub_lbl.setProperty("class", "CardSubtitle")
        rl.addWidget(self.history_header_lbl)
        rl.addWidget(self.history_sub_lbl)

        self.table = create_styled_table(
            ["日期", "工號", "姓名", "目前顯示部門", "上班打卡", "下班打卡", "狀態"],
            stretch_cols=[3],
        )
        rl.addWidget(self.table, 1)
        layout.addWidget(right_card, 1)

    def refresh(self) -> None:
        prev_id = self.emp_combo.currentData()
        self._employees = self.repo.get_all_employees()
        depts = self.repo.get_all_departments()

        self.emp_combo.blockSignals(True)
        self.emp_combo.clear()
        restore_idx = 0
        for idx, emp in enumerate(self._employees):
            self.emp_combo.addItem(f"{emp['emp_id']} {emp['name']}（{emp['dept']}）", emp["emp_id"])
            if emp["emp_id"] == prev_id:
                restore_idx = idx
        if self._employees:
            self.emp_combo.setCurrentIndex(restore_idx)
        self.emp_combo.blockSignals(False)

        self.dept_combo.clear()
        self.dept_combo.addItems(depts)
        self._on_employee_selected()

    def _on_employee_selected(self) -> None:
        emp_id = self.emp_combo.currentData()
        emp = next((e for e in self._employees if e["emp_id"] == emp_id), None)
        if not emp:
            self.table.setRowCount(0)
            return

        self.preview_avatar.set_name(emp["name"])
        self.preview_name.setText(f"{emp['name']}（{emp['emp_id']}）")
        self.preview_dept.setText(f"現職：{emp['dept']} · {emp['title']}（{emp['punch_count']} 筆打卡）")
        self.dept_combo.setCurrentText(emp["dept"])
        self.history_header_lbl.setText(f"{emp['name']} 的所有打卡紀錄")

        rows = self.repo.search_employee_attendance(emp["emp_id"])
        clear_table(self.table)
        self.table.setRowCount(len(rows))
        for idx, r in enumerate(rows):
            self.table.setItem(idx, 0, _text_item(format_date(r["work_date"]), bold=True))
            self.table.setItem(idx, 1, _text_item(r["emp_id"]))
            self.table.setItem(idx, 2, _text_item(r["name"], bold=True))
            self.table.setCellWidget(idx, 3, make_dept_pill(r["dept"]))
            self.table.setItem(idx, 4, _text_item(format_time(r["clock_in"])))
            self.table.setItem(idx, 5, _text_item(format_time(r["clock_out"])))
            self.table.setCellWidget(idx, 6, make_status_pill(r["status"]))

    def _apply_transfer(self) -> None:
        emp_id = self.emp_combo.currentData()
        new_dept = self.dept_combo.currentText().strip()
        if not emp_id:
            return
        try:
            updated = self.repo.transfer_employee_department(emp_id, new_dept)
        except AttendanceDBError as exc:
            QMessageBox.warning(self, "調動失敗", str(exc))
            return

        QMessageBox.information(
            self,
            "調動完成",
            f"已將 {updated['name']}（{updated['emp_id']}）調至「{updated['dept']}」。\n"
            "所有歷史打卡紀錄皆已同步顯示新部門！",
        )
        self.on_data_changed()


class OnboardingPage(QWidget):
    """S5：新進員工登記（還沒打卡也能先建檔），並找出完全沒有打卡紀錄的員工。"""

    def __init__(self, repo: AttendanceRepository, on_data_changed) -> None:
        super().__init__()
        self.repo = repo
        self.on_data_changed = on_data_changed

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        # Left: Add new employee card
        left_card = CardFrame()
        left_card.setMinimumWidth(340)
        left_card.setMaximumWidth(390)
        ll = QVBoxLayout(left_card)
        ll.setContentsMargins(22, 22, 22, 22)
        ll.setSpacing(14)

        ll.addLayout(make_card_header("登記新進員工", "即使尚未開始打卡，也能先寫入員工主檔"))

        form = QFormLayout()
        form.setSpacing(12)
        self.id_input = QLineEdit()
        self.id_input.setPlaceholderText("例如：E07")
        form.addRow("員工編號", self.id_input)

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("例如：王大明")
        form.addRow("姓名", self.name_input)

        self.dept_input = QComboBox()
        self.dept_input.setEditable(True)
        form.addRow("部門", self.dept_input)

        self.title_input = QLineEdit()
        self.title_input.setPlaceholderText("例如：資料工程師")
        form.addRow("職稱", self.title_input)
        ll.addLayout(form)

        add_btn = QPushButton("＋ 新增新進員工")
        style_primary_button(add_btn)
        add_btn.setMinimumHeight(42)
        add_btn.clicked.connect(self._add_employee)
        ll.addWidget(add_btn)

        info_box = QLabel("提示：新增完成後，該員工會立即出現在右側「尚未有打卡紀錄名單」中。")
        info_box.setWordWrap(True)
        info_box.setStyleSheet(
            f"""
            background-color: {PALETTE['emerald_soft']};
            color: {PALETTE['emerald_dark']};
            border-radius: 10px;
            padding: 10px 12px;
            font-size: 12px;
            """
        )
        ll.addWidget(info_box)
        ll.addStretch()
        layout.addWidget(left_card)

        # Right: Employees with zero punch records + all employees summary
        right_col = QVBoxLayout()
        right_col.setSpacing(16)

        no_punch_card = CardFrame()
        nl = QVBoxLayout(no_punch_card)
        nl.setContentsMargins(20, 18, 20, 18)
        header_row = QHBoxLayout()
        header_row.addLayout(make_card_header("完全沒有打卡紀錄的員工", "使用 LEFT JOIN 找出尚未開始打卡的人員"))
        header_row.addStretch()
        self.count_badge = QLabel("0 人")
        self.count_badge.setStyleSheet(
            f"""
            background-color: {PALETTE['violet_soft']};
            color: #5B21B6;
            border-radius: 12px;
            padding: 5px 14px;
            font-size: 12px;
            font-weight: 700;
            """
        )
        header_row.addWidget(self.count_badge)
        nl.addLayout(header_row)

        self.no_punch_table = create_styled_table(
            ["員工編號", "姓名", "部門", "職稱", "狀態", "管理"],
            stretch_cols=[2, 3],
        )
        nl.addWidget(self.no_punch_table, 1)
        right_col.addWidget(no_punch_card, 1)

        all_emp_card = CardFrame()
        al = QVBoxLayout(all_emp_card)
        al.setContentsMargins(20, 18, 20, 18)
        al.addLayout(make_card_header("全員出勤總覽", "顯示每位員工的累積打卡次數與異常統計"))
        self.all_emp_table = create_styled_table(
            ["工號", "姓名", "部門", "職稱", "打卡次數", "遲到", "漏打"],
            stretch_cols=[2, 3],
        )
        al.addWidget(self.all_emp_table, 1)
        right_col.addWidget(all_emp_card, 1)

        layout.addLayout(right_col, 1)

    def refresh(self) -> None:
        depts = self.repo.get_all_departments()
        cur_dept = self.dept_input.currentText()
        self.dept_input.clear()
        self.dept_input.addItems(depts)
        if cur_dept:
            self.dept_input.setCurrentText(cur_dept)

        missing_emps = self.repo.get_employees_without_punches()
        self.count_badge.setText(f"{len(missing_emps)} 人")
        clear_table(self.no_punch_table)
        self.no_punch_table.setRowCount(len(missing_emps))
        for idx, e in enumerate(missing_emps):
            self.no_punch_table.setItem(idx, 0, _text_item(e["emp_id"], bold=True))
            self.no_punch_table.setItem(idx, 1, _text_item(e["name"], bold=True))
            self.no_punch_table.setCellWidget(idx, 2, make_dept_pill(e["dept"]))
            self.no_punch_table.setItem(idx, 3, _text_item(e["title"]))
            self.no_punch_table.setCellWidget(idx, 4, make_status_pill("未打卡"))

            wrap = QWidget()
            wrap.setStyleSheet("background: transparent;")
            wl = QHBoxLayout(wrap)
            wl.setContentsMargins(4, 4, 4, 4)
            wl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            del_btn = QPushButton("移除")
            del_btn.setProperty("class", "DangerSoftButton")
            del_btn.clicked.connect(lambda _checked=False, emp=e: self._delete_employee(emp))
            wl.addWidget(del_btn)
            self.no_punch_table.setCellWidget(idx, 5, wrap)

        all_emps = self.repo.get_all_employees()
        clear_table(self.all_emp_table)
        self.all_emp_table.setRowCount(len(all_emps))
        for idx, e in enumerate(all_emps):
            self.all_emp_table.setItem(idx, 0, _text_item(e["emp_id"], color=PALETTE["text_secondary"]))
            self.all_emp_table.setItem(idx, 1, _text_item(e["name"], bold=True))
            self.all_emp_table.setCellWidget(idx, 2, make_dept_pill(e["dept"]))
            self.all_emp_table.setItem(idx, 3, _text_item(e["title"], color=PALETTE["text_secondary"]))
            self.all_emp_table.setItem(
                idx,
                4,
                _text_item(
                    f"{e['punch_count']} 筆",
                    bold=True,
                    color=PALETTE["violet"] if e["punch_count"] == 0 else PALETTE["text_primary"],
                ),
            )
            self.all_emp_table.setItem(
                idx,
                5,
                _text_item(str(e["late_count"]), color=PALETTE["amber_dark"] if e["late_count"] > 0 else PALETTE["text_muted"]),
            )
            self.all_emp_table.setItem(
                idx,
                6,
                _text_item(str(e["missing_count"]), color=PALETTE["rose_dark"] if e["missing_count"] > 0 else PALETTE["text_muted"]),
            )

    def _add_employee(self) -> None:
        try:
            emp = self.repo.add_employee(
                self.id_input.text(),
                self.name_input.text(),
                self.dept_input.currentText(),
                self.title_input.text(),
            )
        except (ValidationError, DuplicateEmployeeError, AttendanceDBError) as exc:
            QMessageBox.warning(self, "無法新增", str(exc))
            return

        self.id_input.clear()
        self.name_input.clear()
        self.title_input.clear()
        QMessageBox.information(
            self,
            "新增成功",
            f"已成功登記新進員工：{emp['name']}（{emp['emp_id']}）— {emp['dept']} {emp['title']}。\n"
            "已同步顯示於未打卡員工清單！",
        )
        self.on_data_changed()

    def _delete_employee(self, emp: dict[str, Any]) -> None:
        reply = QMessageBox.question(
            self,
            "確認移除",
            f"確定要移除未打卡員工「{emp['name']}（{emp['emp_id']}）」嗎？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            self.repo.delete_employee_without_punches(emp["emp_id"])
        except AttendanceDBError as exc:
            QMessageBox.warning(self, "移除失敗", str(exc))
            return
        self.on_data_changed()


class MainWindow(QMainWindow):
    """主視窗：左側深色導覽列 + 頂部標題列 + 6 個功能頁面。"""

    PAGE_META = [
        ("總覽儀表板", "即時掌握全公司出勤健康度、遲到趨勢與異常警示"),
        ("統計報表", "部門與員工出勤彙總統計表、累積遲到分鐘、平均工時與準時率"),
        ("S1 員工打卡查詢", "輸入姓名查詢個人打卡明細與所屬部門，日期由早到晚排序"),
        ("S2 遲到名單", "上班打卡嚴格晚於 09:00:00 的紀錄（09:00:00 整不算遲到）"),
        ("S3 忘記打卡紀錄", "上班或下班打卡空白的異常紀錄，支援即時補登"),
        ("S4 員工調部門", "僅更新員工主檔一次，歷史打卡報表自動同步新部門"),
        ("S5 新進與未打卡名單", "登記尚未打卡的新進員工，並立即找出零打卡紀錄人員"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.repo = AttendanceRepository()
        self.setWindowTitle("PulseHR — 人資出勤分析平台")
        self.resize(1380, 860)
        self.setMinimumSize(1120, 700)

        central = QWidget()
        central.setObjectName("MainCanvas")
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Sidebar
        sidebar = QWidget()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(248)
        sl = QVBoxLayout(sidebar)
        sl.setContentsMargins(16, 24, 16, 20)
        sl.setSpacing(6)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        logo = QLabel("P")
        logo.setFixedSize(38, 38)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setStyleSheet(
            f"""
            background-color: {PALETTE['indigo']};
            color: #FFFFFF;
            border-radius: 11px;
            font-size: 19px;
            font-weight: 900;
            """
        )
        brand_row.addWidget(logo)
        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        bt = QLabel("PulseHR")
        bt.setObjectName("BrandTitle")
        bs = QLabel("人資出勤分析平台")
        bs.setObjectName("BrandSubtitle")
        brand_text.addWidget(bt)
        brand_text.addWidget(bs)
        brand_row.addLayout(brand_text)
        brand_row.addStretch()
        sl.addLayout(brand_row)
        sl.addSpacing(20)

        nav_label = QLabel("分析與功能")
        nav_label.setObjectName("NavSectionLabel")
        sl.addWidget(nav_label)

        nav_items = [
            ("◈   總覽儀表板", 0),
            ("▦   統計報表", 1),
            ("⌕   S1  員工打卡查詢", 2),
            ("◷   S2  遲到名單", 3),
            ("⚠   S3  忘記打卡紀錄", 4),
            ("⇄   S4  員工調部門", 5),
            ("＋   S5  新進與未打卡", 6),
        ]

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav_buttons: list[QPushButton] = []
        for label, idx in nav_items:
            btn = QPushButton(label)
            btn.setProperty("class", "NavButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, i=idx: self.switch_page(i))
            self.nav_group.addButton(btn, idx)
            self.nav_buttons.append(btn)
            sl.addWidget(btn)

        sl.addStretch()

        # DB Status Card in sidebar footer
        self.status_box = QFrame()
        self.status_box.setStyleSheet(
            """
            background-color: #1E293B;
            border-radius: 12px;
            border: 1px solid #334155;
            """
        )
        sbl = QVBoxLayout(self.status_box)
        sbl.setContentsMargins(14, 12, 14, 12)
        sbl.setSpacing(4)
        self.db_status_lbl = QLabel("● 正在連線資料庫…")
        self.db_status_lbl.setStyleSheet("color: #34D399; font-size: 12px; font-weight: 700; border: none;")
        info = get_connection_info()
        self.db_host_lbl = QLabel(f"{info['host']}:{info['port']} / {info['database']}")
        self.db_host_lbl.setStyleSheet("color: #94A3B8; font-size: 11px; border: none;")
        sbl.addWidget(self.db_status_lbl)
        sbl.addWidget(self.db_host_lbl)
        sl.addWidget(self.status_box)

        root.addWidget(sidebar)

        # Right Main Content Area
        right = QWidget()
        right.setStyleSheet("background: transparent;")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(28, 22, 28, 22)
        rl.setSpacing(18)

        # Header
        header = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        self.page_title = QLabel(self.PAGE_META[0][0])
        self.page_title.setObjectName("PageTitle")
        self.page_subtitle = QLabel(self.PAGE_META[0][1])
        self.page_subtitle.setObjectName("PageSubtitle")
        title_col.addWidget(self.page_title)
        title_col.addWidget(self.page_subtitle)
        header.addLayout(title_col)
        header.addStretch()

        self.stats_btn = QPushButton("▦  統計表")
        style_primary_button(self.stats_btn)
        self.stats_btn.clicked.connect(lambda: self.switch_page(1))
        header.addWidget(self.stats_btn)

        self.refresh_btn = QPushButton("↻  重新整理資料")
        self.refresh_btn.setProperty("class", "SecondaryButton")
        self.refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_btn.clicked.connect(self.refresh_all)
        header.addWidget(self.refresh_btn)
        rl.addLayout(header)

        # Pages
        self.stack = QStackedWidget()
        self.page_overview = OverviewPage(self.repo, self.switch_page)
        self.page_stats = StatisticsPage(self.repo)
        self.page_s1 = SearchAttendancePage(self.repo)
        self.page_s2 = LateListPage(self.repo)
        self.page_s3 = MissingPunchPage(self.repo, self.refresh_all)
        self.page_s4 = DepartmentTransferPage(self.repo, self.refresh_all)
        self.page_s5 = OnboardingPage(self.repo, self.refresh_all)

        for p in (
            self.page_overview,
            self.page_stats,
            self.page_s1,
            self.page_s2,
            self.page_s3,
            self.page_s4,
            self.page_s5,
        ):
            self.stack.addWidget(p)

        rl.addWidget(self.stack, 1)
        root.addWidget(right, 1)

        self.nav_buttons[0].setChecked(True)
        self.refresh_all()

    def switch_page(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        self.nav_buttons[index].setChecked(True)
        title, sub = self.PAGE_META[index]
        self.page_title.setText(title)
        self.page_subtitle.setText(sub)

    def refresh_all(self) -> None:
        try:
            self.repo.ping()
            self.db_status_lbl.setText("● 已連線 PostgreSQL")
            self.db_status_lbl.setStyleSheet("color: #34D399; font-size: 12px; font-weight: 700; border: none;")
            self.page_overview.refresh()
            self.page_stats.refresh()
            self.page_s1.refresh()
            self.page_s2.refresh()
            self.page_s3.refresh()
            self.page_s4.refresh()
            self.page_s5.refresh()
        except AttendanceDBError as exc:
            self.db_status_lbl.setText("● 連線失敗")
            self.db_status_lbl.setStyleSheet("color: #F87171; font-size: 12px; font-weight: 700; border: none;")
            QMessageBox.critical(self, "資料庫連線錯誤", str(exc))


def main() -> int:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setFont(QFont("Microsoft JhengHei UI", 10))
    app.setStyleSheet(APP_STYLESHEET)

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
