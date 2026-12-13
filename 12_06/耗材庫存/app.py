"""總務耗材庫存管理系統（Tkinter + Supabase PostgreSQL）。

涵蓋需求：
- S1：安全水位與補貨清單（現有庫存 <= 安全庫存，缺最多排最前）
- S2：品名關鍵字查詢存放位置與庫存
- S3：登記領用數量並自動扣庫存（禁止超領、禁止負數）
- S4：新增耗材（品號重複禁止新增）與精準刪除誤登單筆資料
- S5：即時顯示目前庫存總金額（SUM(單價 * 現有庫存)）
"""

from __future__ import annotations

import ctypes
import tkinter as tk
from datetime import date, datetime
from tkinter import messagebox, ttk
from typing import Any

from db import (
    CATEGORIES,
    DuplicateItemError,
    InsufficientStockError,
    InventoryError,
    InventoryRepository,
    ItemNotFoundError,
    ValidationError,
    validate_new_item,
)


def _enable_windows_dpi_awareness() -> None:
    """在 Windows 上啟用高 DPI 清晰字體渲染。"""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


class ConsumableInventoryApp:
    """總務耗材庫存管理 Tkinter 主視窗應用程式。"""

    def __init__(self, root: tk.Tk, repo: InventoryRepository | None = None) -> None:
        self.root = root
        self.repo = repo or InventoryRepository()

        self.root.title("總務耗材庫存管理系統 - Supabase")
        self.root.geometry("1160x760")
        self.root.minsize(980, 660)

        self._configure_styles()

        # 狀態變數（S5 總金額與統計、S2 查詢、S3 領用、S4 新增）
        self.total_amount_var = tk.StringVar(value="NT$ --")
        self.total_items_var = tk.StringVar(value="-- 項")
        self.low_stock_count_var = tk.StringVar(value="-- 項")
        self.status_var = tk.StringVar(value="準備連線至 Supabase...")

        self.search_keyword_var = tk.StringVar()
        self.selected_item_id_var = tk.StringVar(value="（尚未選取）")
        self.selected_item_info_var = tk.StringVar(value="請先在上方清單點選一筆耗材")
        self.issue_qty_var = tk.StringVar(value="1")

        self.low_stock_summary_var = tk.StringVar(value="載入中...")

        # S4 新增表單變數
        self.new_item_vars: dict[str, tk.StringVar] = {
            "item_id": tk.StringVar(),
            "name": tk.StringVar(),
            "spec": tk.StringVar(),
            "category": tk.StringVar(value=CATEGORIES[0]),
            "unit": tk.StringVar(),
            "unit_price": tk.StringVar(),
            "current_stock": tk.StringVar(value="0"),
            "safety_stock": tk.StringVar(value="0"),
            "location": tk.StringVar(),
            "last_checked_on": tk.StringVar(),
        }

        self._selected_row_data: dict[str, Any] | None = None
        self._build_ui()

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        if "clam" in style.theme_names():
            style.theme_use("clam")

        default_font = ("Microsoft JhengHei UI", 10)
        heading_font = ("Microsoft JhengHei UI", 10, "bold")
        self.root.option_add("*Font", default_font)

        style.configure("TNotebook.Tab", padding=(14, 7), font=("Microsoft JhengHei UI", 10, "bold"))
        style.configure("Treeview", rowheight=28, font=default_font)
        style.configure("Treeview.Heading", font=heading_font)
        style.configure("Title.TLabel", font=("Microsoft JhengHei UI", 15, "bold"))
        style.configure("KpiLabel.TLabel", font=("Microsoft JhengHei UI", 9), foreground="#4b5563")
        style.configure("KpiMoney.TLabel", font=("Microsoft JhengHei UI", 16, "bold"), foreground="#0f766e")
        style.configure("KpiWarn.TLabel", font=("Microsoft JhengHei UI", 13, "bold"), foreground="#b45309")
        style.configure("KpiCount.TLabel", font=("Microsoft JhengHei UI", 13, "bold"), foreground="#1f2937")
        style.configure("Accent.TButton", font=heading_font)
        style.configure("Danger.TButton", font=heading_font, foreground="#991b1b")

    def _build_ui(self) -> None:
        outer = ttk.Frame(self.root, padding=12)
        outer.pack(fill=tk.BOTH, expand=True)

        self._build_header_kpi(outer)

        self.notebook = ttk.Notebook(outer)
        self.notebook.pack(fill=tk.BOTH, expand=True, pady=(10, 6))

        tab_main = ttk.Frame(self.notebook, padding=10)
        tab_low = ttk.Frame(self.notebook, padding=10)
        tab_add = ttk.Frame(self.notebook, padding=14)

        self.notebook.add(tab_main, text="  🔍 庫存查詢 / 領用 / 刪除 (S2·S3·S4)  ")
        self.notebook.add(tab_low, text="  ⚠️ 安全水位補貨清單 (S1)  ")
        self.notebook.add(tab_add, text="  ➕ 新增耗材登記 (S4)  ")

        self._build_search_issue_tab(tab_main)
        self._build_low_stock_tab(tab_low)
        self._build_add_item_tab(tab_add)

        status_bar = ttk.Label(
            outer,
            textvariable=self.status_var,
            relief=tk.SUNKEN,
            anchor=tk.W,
            padding=(8, 4),
        )
        status_bar.pack(fill=tk.X)

    def _build_header_kpi(self, parent: ttk.Frame) -> None:
        header = ttk.Frame(parent)
        header.pack(fill=tk.X)

        left = ttk.Frame(header)
        left.pack(side=tk.LEFT, fill=tk.Y)
        ttk.Label(left, text="總務耗材庫存管理系統", style="Title.TLabel").pack(anchor=tk.W)
        ttk.Label(
            left,
            text="資料來源：Supabase PostgreSQL（public.\"耗材庫存\"）",
            foreground="#6b7280",
        ).pack(anchor=tk.W, pady=(2, 0))

        right = ttk.Frame(header)
        right.pack(side=tk.RIGHT)

        # S5 庫存總金額卡片
        kpi_money = ttk.LabelFrame(right, text=" S5 目前庫存總金額 ", padding=(12, 6))
        kpi_money.pack(side=tk.LEFT, padx=(0, 8))
        ttk.Label(kpi_money, textvariable=self.total_amount_var, style="KpiMoney.TLabel").pack(anchor=tk.E)

        kpi_low = ttk.LabelFrame(right, text=" S1 應補貨品項 ", padding=(12, 6))
        kpi_low.pack(side=tk.LEFT, padx=(0, 8))
        ttk.Label(kpi_low, textvariable=self.low_stock_count_var, style="KpiWarn.TLabel").pack(anchor=tk.E)

        kpi_total = ttk.LabelFrame(right, text=" 總品項數 ", padding=(12, 6))
        kpi_total.pack(side=tk.LEFT, padx=(0, 8))
        ttk.Label(kpi_total, textvariable=self.total_items_var, style="KpiCount.TLabel").pack(anchor=tk.E)

        ttk.Button(
            right,
            text="🔄 全部重新整理",
            command=self.refresh_all,
            style="Accent.TButton",
        ).pack(side=tk.LEFT, ipady=8)

    def _build_search_issue_tab(self, parent: ttk.Frame) -> None:
        # S2 關鍵字查詢列
        search_frame = ttk.LabelFrame(parent, text=" S2 品名關鍵字查詢存放位置與庫存 ", padding=8)
        search_frame.pack(fill=tk.X, pady=(0, 8))

        ttk.Label(search_frame, text="品名關鍵字：").pack(side=tk.LEFT)
        search_entry = ttk.Entry(search_frame, textvariable=self.search_keyword_var, width=32)
        search_entry.pack(side=tk.LEFT, padx=(4, 8))
        search_entry.bind("<Return>", lambda _e: self.refresh_search_results())

        ttk.Button(
            search_frame,
            text="查詢",
            command=self.refresh_search_results,
            style="Accent.TButton",
        ).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(
            search_frame,
            text="顯示全部",
            command=self._clear_search,
        ).pack(side=tk.LEFT, padx=(0, 12))
        ttk.Label(
            search_frame,
            text="提示：輸入「碳粉」即可列出所有碳粉匣的品名、庫存與存放位置；點選列表項目可進行領用或刪除。",
            foreground="#6b7280",
        ).pack(side=tk.LEFT)

        # 清單表格
        columns = ("品號", "品名", "規格", "類別", "單位", "單價", "現有庫存", "安全庫存", "存放位置", "最後盤點日")
        tree_frame = ttk.Frame(parent)
        tree_frame.pack(fill=tk.BOTH, expand=True)

        self.main_tree = ttk.Treeview(tree_frame, columns=columns, show="headings", selectmode="browse")
        col_widths = {
            "品號": 115,
            "品名": 150,
            "規格": 140,
            "類別": 85,
            "單位": 55,
            "單價": 75,
            "現有庫存": 80,
            "安全庫存": 80,
            "存放位置": 160,
            "最後盤點日": 100,
        }
        numeric_cols = {"單價", "現有庫存", "安全庫存"}
        for col in columns:
            anchor = tk.E if col in numeric_cols else (tk.CENTER if col in {"單位", "最後盤點日"} else tk.W)
            self.main_tree.heading(col, text=col)
            self.main_tree.column(col, width=col_widths[col], minwidth=50, anchor=anchor)

        self.main_tree.tag_configure("zero_stock", background="#fee2e2")
        self.main_tree.tag_configure("low_stock", background="#fef3c7")

        y_scroll = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.main_tree.yview)
        x_scroll = ttk.Scrollbar(tree_frame, orient=tk.HORIZONTAL, command=self.main_tree.xview)
        self.main_tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        self.main_tree.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")
        tree_frame.rowconfigure(0, weight=1)
        tree_frame.columnconfigure(0, weight=1)

        self.main_tree.bind("<<TreeviewSelect>>", self._on_main_tree_select)

        # 下方操作面板：S3 領用 + S4 刪除
        action_frame = ttk.Frame(parent)
        action_frame.pack(fill=tk.X, pady=(10, 0))

        issue_box = ttk.LabelFrame(action_frame, text=" S3 登記領用（自動扣庫存，超領時擋下） ", padding=10)
        issue_box.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 8))

        info_row = ttk.Frame(issue_box)
        info_row.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(info_row, text="已選品項：").pack(side=tk.LEFT)
        ttk.Label(
            info_row,
            textvariable=self.selected_item_info_var,
            font=("Microsoft JhengHei UI", 10, "bold"),
            foreground="#1e40af",
        ).pack(side=tk.LEFT)

        ctrl_row = ttk.Frame(issue_box)
        ctrl_row.pack(fill=tk.X)
        ttk.Label(ctrl_row, text="品號：").pack(side=tk.LEFT)
        ttk.Label(ctrl_row, textvariable=self.selected_item_id_var, width=16).pack(side=tk.LEFT, padx=(0, 12))
        ttk.Label(ctrl_row, text="領用數量：").pack(side=tk.LEFT)
        qty_entry = ttk.Entry(ctrl_row, textvariable=self.issue_qty_var, width=10)
        qty_entry.pack(side=tk.LEFT, padx=(4, 10))
        qty_entry.bind("<Return>", lambda _e: self._handle_issue_item())

        ttk.Button(
            ctrl_row,
            text="確認領用（扣庫存）",
            command=self._handle_issue_item,
            style="Accent.TButton",
        ).pack(side=tk.LEFT)

        delete_box = ttk.LabelFrame(action_frame, text=" S4 刪除誤登資料（僅刪指定一筆） ", padding=10)
        delete_box.pack(side=tk.LEFT, fill=tk.Y)
        ttk.Label(
            delete_box,
            text="點選上方誤登的耗材後執行刪除，\n系統會再次確認品號並僅刪除該筆。",
            foreground="#4b5563",
        ).pack(anchor=tk.W, pady=(0, 8))
        ttk.Button(
            delete_box,
            text="🗑 刪除選取耗材",
            command=self._handle_delete_item,
            style="Danger.TButton",
        ).pack(fill=tk.X)

    def _build_low_stock_tab(self, parent: ttk.Frame) -> None:
        top_bar = ttk.Frame(parent)
        top_bar.pack(fill=tk.X, pady=(0, 8))

        ttk.Label(
            top_bar,
            textvariable=self.low_stock_summary_var,
            font=("Microsoft JhengHei UI", 10, "bold"),
            foreground="#b45309",
        ).pack(side=tk.LEFT)
        ttk.Button(
            top_bar,
            text="重新整理補貨清單",
            command=self.refresh_low_stock,
        ).pack(side=tk.RIGHT)

        columns = (
            "品號",
            "品名",
            "規格",
            "類別",
            "單位",
            "現有庫存",
            "安全庫存",
            "需補數量",
            "存放位置",
            "單價",
            "預估補貨金額",
        )
        tree_frame = ttk.Frame(parent)
        tree_frame.pack(fill=tk.BOTH, expand=True)

        self.low_tree = ttk.Treeview(tree_frame, columns=columns, show="headings", selectmode="browse")
        col_widths = {
            "品號": 115,
            "品名": 150,
            "規格": 135,
            "類別": 85,
            "單位": 55,
            "現有庫存": 80,
            "安全庫存": 80,
            "需補數量": 85,
            "存放位置": 160,
            "單價": 75,
            "預估補貨金額": 110,
        }
        numeric_cols = {"現有庫存", "安全庫存", "需補數量", "單價", "預估補貨金額"}
        for col in columns:
            anchor = tk.E if col in numeric_cols else (tk.CENTER if col == "單位" else tk.W)
            self.low_tree.heading(col, text=col)
            self.low_tree.column(col, width=col_widths[col], minwidth=50, anchor=anchor)

        self.low_tree.tag_configure("critical", background="#fee2e2")
        self.low_tree.tag_configure("at_safety", background="#fef3c7")

        y_scroll = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.low_tree.yview)
        x_scroll = ttk.Scrollbar(tree_frame, orient=tk.HORIZONTAL, command=self.low_tree.xview)
        self.low_tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        self.low_tree.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")
        tree_frame.rowconfigure(0, weight=1)
        tree_frame.columnconfigure(0, weight=1)

    def _build_add_item_tab(self, parent: ttk.Frame) -> None:
        card = ttk.LabelFrame(parent, text=" S4 登記新進耗材（品號不可重複） ", padding=16)
        card.pack(fill=tk.X, anchor=tk.N)

        fields = [
            ("品號 *", "item_id", "entry", "唯一識別碼，例：STA-GLUE-01"),
            ("品名 *", "name", "entry", "例：口紅膠"),
            ("規格", "spec", "entry", "選填，例：15g"),
            ("類別 *", "category", "combo", "限定：紙張 / 碳粉墨水 / 文具 / 清潔用品"),
            ("單位 *", "unit", "entry", "例：支 / 盒 / 包 / 箱"),
            ("單價 *", "unit_price", "entry", "非負整數（新台幣）"),
            ("現有庫存 *", "current_stock", "entry", "非負整數，預設 0"),
            ("安全庫存 *", "safety_stock", "entry", "非負整數，預設 0"),
            ("存放位置 *", "location", "entry", "例：3F 總務庫房 D-02"),
            ("最後盤點日", "last_checked_on", "date", "選填，格式 YYYY-MM-DD"),
        ]

        for row_idx, (label_text, key, widget_type, hint) in enumerate(fields):
            ttk.Label(card, text=label_text, width=12, anchor=tk.E).grid(
                row=row_idx, column=0, sticky=tk.E, padx=(0, 10), pady=6
            )
            var = self.new_item_vars[key]
            if widget_type == "combo":
                widget: tk.Widget = ttk.Combobox(
                    card, textvariable=var, values=CATEGORIES, state="readonly", width=34
                )
                widget.grid(row=row_idx, column=1, sticky=tk.W, pady=6)
            elif widget_type == "date":
                date_box = ttk.Frame(card)
                date_box.grid(row=row_idx, column=1, sticky=tk.W, pady=6)
                ttk.Entry(date_box, textvariable=var, width=22).pack(side=tk.LEFT)
                ttk.Button(
                    date_box,
                    text="填入今天",
                    command=lambda: self.new_item_vars["last_checked_on"].set(date.today().isoformat()),
                ).pack(side=tk.LEFT, padx=(8, 0))
            else:
                ttk.Entry(card, textvariable=var, width=37).grid(
                    row=row_idx, column=1, sticky=tk.W, pady=6
                )

            ttk.Label(card, text=hint, foreground="#6b7280").grid(
                row=row_idx, column=2, sticky=tk.W, padx=(12, 0), pady=6
            )

        btn_row = ttk.Frame(card)
        btn_row.grid(row=len(fields), column=1, columnspan=2, sticky=tk.W, pady=(14, 4))
        ttk.Button(
            btn_row,
            text="確認新增耗材",
            command=self._handle_add_item,
            style="Accent.TButton",
        ).pack(side=tk.LEFT, padx=(0, 10), ipady=4)
        ttk.Button(
            btn_row,
            text="清空表單",
            command=self._clear_add_form,
        ).pack(side=tk.LEFT, ipady=4)

    def _set_status(self, message: str) -> None:
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.status_var.set(f"[{timestamp}] {message}")

    def _run_with_busy_cursor(self, fn: Any) -> Any:
        self.root.config(cursor="watch")
        self.root.update_idletasks()
        try:
            return fn()
        finally:
            self.root.config(cursor="")

    def refresh_all(self) -> None:
        """重新整理 S1、S2 與 S5 全部畫面資料。"""
        try:
            self._run_with_busy_cursor(self._refresh_all_impl)
            self._set_status("已從 Supabase 同步最新庫存與總金額。")
        except InventoryError as exc:
            messagebox.showerror("資料庫錯誤", str(exc))
            self._set_status(f"操作失敗：{exc}")
        except Exception as exc:
            messagebox.showerror("連線錯誤", f"無法連線或查詢 Supabase：\n{exc}")
            self._set_status(f"連線失敗：{exc}")

    def _refresh_all_impl(self) -> None:
        with self.repo.connect() as conn:
            self._load_summary(conn)
            self._load_search_results(conn)
            self._load_low_stock(conn)

    def refresh_search_results(self) -> None:
        """只重新查詢 S2 清單並更新 S5 摘要。"""
        try:
            def _task() -> None:
                with self.repo.connect() as conn:
                    self._load_summary(conn)
                    self._load_search_results(conn)

            self._run_with_busy_cursor(_task)
            kw = self.search_keyword_var.get().strip()
            msg = f"關鍵字「{kw}」查詢完成。" if kw else "已顯示全部耗材清單。"
            self._set_status(msg)
        except Exception as exc:
            messagebox.showerror("查詢失敗", str(exc))
            self._set_status(f"查詢失敗：{exc}")

    def refresh_low_stock(self) -> None:
        """重新整理 S1 補貨清單與 S5 摘要。"""
        try:
            def _task() -> None:
                with self.repo.connect() as conn:
                    self._load_summary(conn)
                    self._load_low_stock(conn)

            self._run_with_busy_cursor(_task)
            self._set_status("已更新安全水位補貨清單。")
        except Exception as exc:
            messagebox.showerror("查詢失敗", str(exc))
            self._set_status(f"更新補貨清單失敗：{exc}")

    def _clear_search(self) -> None:
        self.search_keyword_var.set("")
        self.refresh_search_results()

    def _load_summary(self, conn: Any) -> None:
        summary = self.repo.get_inventory_summary(conn=conn)
        self.total_amount_var.set(f"NT$ {summary['total_amount']:,}")
        self.total_items_var.set(f"{summary['total_items']} 項")
        self.low_stock_count_var.set(f"{summary['low_stock_count']} 項")

    def _load_search_results(self, conn: Any) -> None:
        keyword = self.search_keyword_var.get()
        rows = self.repo.search_items_by_name(keyword, conn=conn)

        prev_id = self._selected_row_data["品號"] if self._selected_row_data else None
        self.main_tree.delete(*self.main_tree.get_children())

        restored_iid: str | None = None
        for row in rows:
            stock = int(row["現有庫存"])
            safety = int(row["安全庫存"])
            tags: tuple[str, ...] = ()
            if stock == 0:
                tags = ("zero_stock",)
            elif stock <= safety:
                tags = ("low_stock",)

            values = (
                row["品號"],
                row["品名"],
                row["規格"] or "",
                row["類別"],
                row["單位"],
                f"{row['單價']:,}",
                row["現有庫存"],
                row["安全庫存"],
                row["存放位置"],
                row["最後盤點日"].isoformat() if row["最後盤點日"] else "",
            )
            iid = self.main_tree.insert("", tk.END, values=values, tags=tags)
            if prev_id and row["品號"] == prev_id:
                restored_iid = iid

        if restored_iid:
            self.main_tree.selection_set(restored_iid)
            self.main_tree.see(restored_iid)
        else:
            self._clear_selection_display()

    def _load_low_stock(self, conn: Any) -> None:
        rows = self.repo.get_low_stock_items(conn=conn)
        self.low_tree.delete(*self.low_tree.get_children())

        total_restock_cost = 0
        for row in rows:
            gap = int(row["需補數量"])
            est_cost = int(row["預估補貨金額"])
            total_restock_cost += est_cost
            tag = "critical" if gap > 0 else "at_safety"

            values = (
                row["品號"],
                row["品名"],
                row["規格"] or "",
                row["類別"],
                row["單位"],
                row["現有庫存"],
                row["安全庫存"],
                gap,
                row["存放位置"],
                f"{row['單價']:,}",
                f"{est_cost:,}",
            )
            self.low_tree.insert("", tk.END, values=values, tags=(tag,))

        self.low_stock_summary_var.set(
            f"共 {len(rows)} 項耗材低於或等於安全水位（缺最多排最前面），"
            f"補齊至安全水位預估總金額：NT$ {total_restock_cost:,}"
        )

    def _clear_selection_display(self) -> None:
        self._selected_row_data = None
        self.selected_item_id_var.set("（尚未選取）")
        self.selected_item_info_var.set("請先在上方清單點選一筆耗材")

    def _on_main_tree_select(self, _event: Any) -> None:
        selected = self.main_tree.selection()
        if not selected:
            self._clear_selection_display()
            return
        values = self.main_tree.item(selected[0], "values")
        item_id, name, _spec, _cat, unit, _price, stock, _safety, location, _date = values
        self._selected_row_data = {
            "品號": item_id,
            "品名": name,
            "單位": unit,
            "現有庫存": int(stock),
            "存放位置": location,
        }
        self.selected_item_id_var.set(item_id)
        self.selected_item_info_var.set(
            f"{name}｜目前庫存：{stock} {unit}｜位置：{location}"
        )

    def _handle_issue_item(self) -> None:
        if not self._selected_row_data:
            messagebox.showwarning("尚未選取", "請先在清單中點選要領用的耗材品項。")
            return

        item_id = self._selected_row_data["品號"]
        qty_text = self.issue_qty_var.get()

        try:
            result = self._run_with_busy_cursor(lambda: self.repo.issue_item(item_id, qty_text))
        except (ValidationError, InsufficientStockError, ItemNotFoundError) as exc:
            messagebox.showwarning("無法領用", str(exc))
            self._set_status(f"領用已擋下：{exc}")
            return
        except Exception as exc:
            messagebox.showerror("領用失敗", f"更新資料庫時發生錯誤：\n{exc}")
            self._set_status(f"領用失敗：{exc}")
            return

        self.refresh_all()
        msg = (
            f"領用登記完成：「{result['品名']}（{result['品號']}）」"
            f"剩餘庫存 {result['現有庫存']} {result['單位']}。"
        )
        messagebox.showinfo("領用成功", msg)
        self._set_status(msg)

    def _handle_delete_item(self) -> None:
        if not self._selected_row_data:
            messagebox.showwarning("尚未選取", "請先在清單中點選要刪除的那一筆耗材。")
            return

        item = self._selected_row_data
        confirm = messagebox.askyesno(
            "確認刪除指定耗材",
            (
                f"確定要刪除以下這一筆資料嗎？（只會刪除此指定品號）\n\n"
                f"品號：{item['品號']}\n"
                f"品名：{item['品名']}\n"
                f"現有庫存：{item['現有庫存']} {item['單位']}\n"
                f"存放位置：{item['存放位置']}\n\n"
                f"此操作無法復原。"
            ),
            icon="warning",
        )
        if not confirm:
            return

        try:
            deleted = self._run_with_busy_cursor(lambda: self.repo.delete_item(item["品號"]))
        except (ValidationError, ItemNotFoundError) as exc:
            messagebox.showwarning("刪除失敗", str(exc))
            self._set_status(f"刪除失敗：{exc}")
            return
        except Exception as exc:
            messagebox.showerror("刪除失敗", f"刪除資料庫資料時發生錯誤：\n{exc}")
            self._set_status(f"刪除失敗：{exc}")
            return

        self._clear_selection_display()
        self.refresh_all()
        msg = f"已刪除「{deleted['品名']}（{deleted['品號']}）」。"
        messagebox.showinfo("刪除完成", msg)
        self._set_status(msg)

    def _handle_add_item(self) -> None:
        try:
            new_item = validate_new_item(
                item_id=self.new_item_vars["item_id"].get(),
                name=self.new_item_vars["name"].get(),
                spec=self.new_item_vars["spec"].get(),
                category=self.new_item_vars["category"].get(),
                unit=self.new_item_vars["unit"].get(),
                unit_price=self.new_item_vars["unit_price"].get(),
                current_stock=self.new_item_vars["current_stock"].get(),
                safety_stock=self.new_item_vars["safety_stock"].get(),
                location=self.new_item_vars["location"].get(),
                last_checked_on=self.new_item_vars["last_checked_on"].get(),
            )
            created = self._run_with_busy_cursor(lambda: self.repo.add_item(new_item))
        except (ValidationError, DuplicateItemError) as exc:
            messagebox.showwarning("無法新增耗材", str(exc))
            self._set_status(f"新增已擋下：{exc}")
            return
        except Exception as exc:
            messagebox.showerror("新增失敗", f"寫入資料庫時發生錯誤：\n{exc}")
            self._set_status(f"新增失敗：{exc}")
            return

        self._clear_add_form()
        self.refresh_all()
        msg = f"已新增耗材「{created['品名']}（{created['品號']}）」，庫存 {created['現有庫存']}。"
        messagebox.showinfo("新增成功", msg)
        self._set_status(msg)

    def _clear_add_form(self) -> None:
        defaults = {
            "category": CATEGORIES[0],
            "current_stock": "0",
            "safety_stock": "0",
        }
        for key, var in self.new_item_vars.items():
            var.set(defaults.get(key, ""))


def main() -> None:
    """應用程式進入點。"""
    _enable_windows_dpi_awareness()
    root = tk.Tk()
    app = ConsumableInventoryApp(root)
    root.after(100, app.refresh_all)
    root.mainloop()


if __name__ == "__main__":
    main()
