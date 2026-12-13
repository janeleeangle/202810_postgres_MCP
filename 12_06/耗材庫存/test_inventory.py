"""S1～S5 需求自動化整合測試（使用交易 Rollback，不污染 Supabase 正式資料）。"""

from __future__ import annotations

import tkinter as tk
import unittest
from datetime import date

from app import ConsumableInventoryApp
from db import (
    DuplicateItemError,
    InsufficientStockError,
    InventoryRepository,
    ValidationError,
    validate_new_item,
)


class TestConsumableInventoryStories(unittest.TestCase):
    """驗證 S1～S5 業務邏輯與 Tkinter UI 整合。"""

    def setUp(self) -> None:
        self.repo = InventoryRepository()

    def test_s1_low_stock_sorted_by_gap_desc(self) -> None:
        """S1：列出所有現有庫存 <= 安全庫存的品項，且缺最多的排最前面。"""
        rows = self.repo.get_low_stock_items()
        self.assertGreater(len(rows), 0)
        gaps = [row["安全庫存"] - row["現有庫存"] for row in rows]
        for row, gap in zip(rows, gaps):
            self.assertLessEqual(row["現有庫存"], row["安全庫存"])
            self.assertEqual(row["需補數量"], gap)
        self.assertEqual(gaps, sorted(gaps, reverse=True))

    def test_s2_search_toner_by_keyword(self) -> None:
        """S2：輸入「碳粉」列出所有碳粉匣的品名、庫存與存放位置。"""
        rows = self.repo.search_items_by_name("碳粉")
        self.assertEqual(len(rows), 4)
        for row in rows:
            self.assertIn("碳粉", row["品名"])
            self.assertIn("現有庫存", row)
            self.assertIn("存放位置", row)
            self.assertTrue(row["存放位置"])

    def test_s3_issue_item_deduct_and_block_overdraw(self) -> None:
        """S3：領用後庫存減少；領用量超過現有庫存時擋下且不變負數。"""
        with self.repo.connect() as conn:
            try:
                # 挑選庫存為 1 的 MAT-T-HP05
                before = next(
                    r for r in self.repo.search_items_by_name("HP 黑色碳粉匣", conn=conn)
                    if r["品號"] == "MAT-T-HP05"
                )
                orig_stock = before["現有庫存"]
                self.assertGreaterEqual(orig_stock, 1)

                # 超過庫存應被擋下
                with self.assertRaises(InsufficientStockError):
                    self.repo.issue_item("MAT-T-HP05", orig_stock + 1, conn=conn)

                # 0 或負數應被擋下
                with self.assertRaises(ValidationError):
                    self.repo.issue_item("MAT-T-HP05", 0, conn=conn)

                # 正常領用 1 應成功減少
                updated = self.repo.issue_item("MAT-T-HP05", 1, conn=conn)
                self.assertEqual(updated["現有庫存"], orig_stock - 1)
                self.assertGreaterEqual(updated["現有庫存"], 0)
            finally:
                conn.rollback()

    def test_s4_add_duplicate_blocked_and_delete_exact_row(self) -> None:
        """S4：品號重複不能新增；刪除只刪指定那一筆。"""
        with self.repo.connect() as conn:
            try:
                baseline = self.repo.get_inventory_summary(conn=conn)["total_items"]

                # 重複品號必須被拒絕
                dup_item = validate_new_item(
                    item_id="MAT-T-HP05",
                    name="重複品號測試",
                    spec=None,
                    category="碳粉墨水",
                    unit="支",
                    unit_price=100,
                    current_stock=1,
                    safety_stock=1,
                    location="測試區",
                )
                with self.assertRaises(DuplicateItemError):
                    self.repo.add_item(dup_item, conn=conn)

                # 新增一筆全新耗材
                new_item = validate_new_item(
                    item_id="TEST-GLUE-999",
                    name="測試用口紅膠",
                    spec="15g",
                    category="文具",
                    unit="支",
                    unit_price=30,
                    current_stock=5,
                    safety_stock=2,
                    location="3F 總務庫房 D-02",
                    last_checked_on=date(2026, 12, 6),
                )
                created = self.repo.add_item(new_item, conn=conn)
                self.assertEqual(created["品號"], "TEST-GLUE-999")
                self.assertEqual(
                    self.repo.get_inventory_summary(conn=conn)["total_items"],
                    baseline + 1,
                )

                # 只刪除指定那一筆
                deleted = self.repo.delete_item("TEST-GLUE-999", conn=conn)
                self.assertEqual(deleted["品號"], "TEST-GLUE-999")
                self.assertEqual(
                    self.repo.get_inventory_summary(conn=conn)["total_items"],
                    baseline,
                )
            finally:
                conn.rollback()

    def test_s5_total_inventory_amount_matches_sum_of_price_times_stock(self) -> None:
        """S5：總金額等於每項單價 * 現有庫存之加總。"""
        all_rows = self.repo.search_items_by_name("")
        expected_total = sum(row["單價"] * row["現有庫存"] for row in all_rows)
        summary = self.repo.get_inventory_summary()
        self.assertEqual(summary["total_amount"], expected_total)
        self.assertEqual(summary["total_items"], len(all_rows))

    def test_tkinter_ui_initial_load_smoke(self) -> None:
        """驗證 Tkinter 視窗可正常建立並載入 S1/S2/S5 畫面資料。"""
        root = tk.Tk()
        root.withdraw()
        try:
            app = ConsumableInventoryApp(root, repo=self.repo)
            app.refresh_all()

            self.assertEqual(len(app.main_tree.get_children()), 25)
            self.assertGreater(len(app.low_tree.get_children()), 0)
            self.assertTrue(app.total_amount_var.get().startswith("NT$ "))

            app.search_keyword_var.set("碳粉")
            app.refresh_search_results()
            self.assertEqual(len(app.main_tree.get_children()), 4)
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main(verbosity=2)
