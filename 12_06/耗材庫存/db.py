"""Supabase PostgreSQL 資料存取層（對應 public."耗材庫存" 資料表）。"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import psycopg
from dotenv import load_dotenv
from psycopg import errors
from psycopg.rows import dict_row

CATEGORIES: tuple[str, ...] = ("紙張", "碳粉墨水", "文具", "清潔用品")


class InventoryError(Exception):
    """耗材庫存系統業務邏輯錯誤基底類別。"""


class ValidationError(InventoryError):
    """輸入資料格式或業務規則驗證失敗。"""


class DuplicateItemError(InventoryError):
    """品號重複錯誤（違反主鍵唯一性）。"""


class InsufficientStockError(InventoryError):
    """領用數量超過現有庫存。"""


class ItemNotFoundError(InventoryError):
    """找不到指定的耗材品號。"""


@dataclass(frozen=True)
class ConsumableItem:
    """代表「耗材庫存」資料表的單筆耗材資料。"""

    item_id: str
    name: str
    spec: str | None
    category: str
    unit: str
    unit_price: int
    current_stock: int
    safety_stock: int
    location: str
    last_checked_on: date | None = None


def load_env_config() -> Path | None:
    """從專案根目錄或上層目錄載入 .env 設定檔。"""
    current = Path(__file__).resolve().parent
    for parent in (current, *current.parents):
        candidate = parent / ".env"
        if candidate.is_file():
            load_dotenv(dotenv_path=candidate, override=False)
            return candidate
    return None


def _escape_like(value: str) -> str:
    """跳脫 LIKE/ILIKE 萬用字元（\\, %, _）。"""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _parse_non_negative_int(value: Any, field_label: str) -> int:
    """將輸入值轉為非負整數，否則拋出 ValidationError。"""
    if isinstance(value, bool):
        raise ValidationError(f"「{field_label}」必須為整數。")
    try:
        parsed = int(str(value).strip())
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"「{field_label}」必須為整數。") from exc
    if parsed < 0:
        raise ValidationError(f"「{field_label}」不可為負數。")
    return parsed


def _parse_positive_int(value: Any, field_label: str) -> int:
    """將輸入值轉為大於 0 的正整數，否則拋出 ValidationError。"""
    parsed = _parse_non_negative_int(value, field_label)
    if parsed <= 0:
        raise ValidationError(f"「{field_label}」必須大於 0。")
    return parsed


def _parse_optional_date(value: Any, field_label: str) -> date | None:
    """解析選填的 YYYY-MM-DD 日期字串。"""
    if value is None:
        return None
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise ValidationError(f"「{field_label}」格式必須為 YYYY-MM-DD（例如 2026-12-06）。") from exc


def validate_new_item(
    *,
    item_id: str,
    name: str,
    spec: str | None,
    category: str,
    unit: str,
    unit_price: Any,
    current_stock: Any,
    safety_stock: Any,
    location: str,
    last_checked_on: Any = None,
) -> ConsumableItem:
    """驗證並建立準備寫入資料庫的 ConsumableItem。"""
    clean_id = item_id.strip()
    if not clean_id:
        raise ValidationError("「品號」為必填欄位。")
    if len(clean_id) > 20:
        raise ValidationError("「品號」長度不可超過 20 字元。")

    clean_name = name.strip()
    if not clean_name:
        raise ValidationError("「品名」為必填欄位。")
    if len(clean_name) > 100:
        raise ValidationError("「品名」長度不可超過 100 字元。")

    clean_spec = spec.strip() if spec and spec.strip() else None
    if clean_spec and len(clean_spec) > 100:
        raise ValidationError("「規格」長度不可超過 100 字元。")

    clean_category = category.strip()
    if clean_category not in CATEGORIES:
        raise ValidationError(f"「類別」必須為以下之一：{', '.join(CATEGORIES)}。")

    clean_unit = unit.strip()
    if not clean_unit:
        raise ValidationError("「單位」為必填欄位。")
    if len(clean_unit) > 10:
        raise ValidationError("「單位」長度不可超過 10 字元。")

    clean_location = location.strip()
    if not clean_location:
        raise ValidationError("「存放位置」為必填欄位。")
    if len(clean_location) > 100:
        raise ValidationError("「存放位置」長度不可超過 100 字元。")

    return ConsumableItem(
        item_id=clean_id,
        name=clean_name,
        spec=clean_spec,
        category=clean_category,
        unit=clean_unit,
        unit_price=_parse_non_negative_int(unit_price, "單價"),
        current_stock=_parse_non_negative_int(current_stock, "現有庫存"),
        safety_stock=_parse_non_negative_int(safety_stock, "安全庫存"),
        location=clean_location,
        last_checked_on=_parse_optional_date(last_checked_on, "最後盤點日"),
    )


class InventoryRepository:
    """封裝 S1～S5 所需之 Supabase PostgreSQL 查詢與異動操作。"""

    def __init__(self, env_loaded: bool = False) -> None:
        if not env_loaded:
            load_env_config()

    def connect(self) -> psycopg.Connection[dict[str, Any]]:
        """依據 .env 設定建立 PostgreSQL 連線。"""
        host = os.getenv("PGHOST")
        port = os.getenv("PGPORT", "5432")
        dbname = os.getenv("PGDATABASE", "postgres")
        user = os.getenv("PGUSER")
        password = os.getenv("PGPASSWORD")
        sslmode = os.getenv("PGSSLMODE", "require")

        if host and user and password and password != "[YOUR-DATABASE-PASSWORD]":
            return psycopg.connect(
                host=host,
                port=port,
                dbname=dbname,
                user=user,
                password=password,
                sslmode=sslmode,
                connect_timeout=10,
                row_factory=dict_row,
            )

        database_url = os.getenv("DATABASE_URL", "")
        if database_url and "[YOUR-DATABASE-PASSWORD]" not in database_url:
            return psycopg.connect(
                database_url,
                sslmode=sslmode,
                connect_timeout=10,
                row_factory=dict_row,
            )

        raise InventoryError(
            "找不到有效的資料庫連線設定，請確認專案根目錄的 .env 已填入正確密碼。"
        )

    def get_low_stock_items(
        self, conn: psycopg.Connection[dict[str, Any]] | None = None
    ) -> list[dict[str, Any]]:
        """S1：列出所有「現有庫存 <= 安全庫存」的品項，缺最多的排最前面。"""
        sql = """
            SELECT
                "品號",
                "品名",
                "規格",
                "類別",
                "單位",
                "單價",
                "現有庫存",
                "安全庫存",
                ("安全庫存" - "現有庫存") AS "需補數量",
                (("安全庫存" - "現有庫存")::bigint * "單價") AS "預估補貨金額",
                "存放位置"
            FROM public."耗材庫存"
            WHERE "現有庫存" <= "安全庫存"
            ORDER BY ("安全庫存" - "現有庫存") DESC, "現有庫存" ASC, "品號" ASC;
        """
        if conn is not None:
            with conn.cursor() as cur:
                cur.execute(sql)
                return list(cur.fetchall())
        with self.connect() as managed_conn:
            with managed_conn.cursor() as cur:
                cur.execute(sql)
                return list(cur.fetchall())

    def search_items_by_name(
        self,
        keyword: str = "",
        conn: psycopg.Connection[dict[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        """S2：用品名關鍵字查詢耗材的品名、庫存與存放位置等資訊。"""
        clean_kw = keyword.strip()
        base_select = """
            SELECT
                "品號",
                "品名",
                "規格",
                "類別",
                "單位",
                "單價",
                "現有庫存",
                "安全庫存",
                "存放位置",
                "最後盤點日"
            FROM public."耗材庫存"
        """
        if clean_kw:
            sql = (
                base_select
                + """
                WHERE "品名" ILIKE %s ESCAPE '\\'
                ORDER BY "品號" ASC;
                """
            )
            params: tuple[Any, ...] = (f"%{_escape_like(clean_kw)}%",)
        else:
            sql = base_select + ' ORDER BY "品號" ASC;'
            params = ()

        if conn is not None:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                return list(cur.fetchall())
        with self.connect() as managed_conn:
            with managed_conn.cursor() as cur:
                cur.execute(sql, params)
                return list(cur.fetchall())

    def issue_item(
        self,
        item_id: str,
        quantity: Any,
        conn: psycopg.Connection[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """S3：登記領用數量並原子扣減庫存；若領用量超過現有庫存則擋下。"""
        clean_id = item_id.strip()
        if not clean_id:
            raise ValidationError("請先選擇或輸入要領用的「品號」。")
        qty = _parse_positive_int(quantity, "領用數量")

        def _execute(active_conn: psycopg.Connection[dict[str, Any]]) -> dict[str, Any]:
            update_sql = """
                UPDATE public."耗材庫存"
                SET "現有庫存" = "現有庫存" - %s
                WHERE "品號" = %s
                  AND "現有庫存" >= %s
                RETURNING "品號", "品名", "單位", "現有庫存";
            """
            with active_conn.cursor() as cur:
                cur.execute(update_sql, (qty, clean_id, qty))
                updated = cur.fetchone()
                if updated is not None:
                    return updated

                cur.execute(
                    'SELECT "品號", "品名", "單位", "現有庫存" FROM public."耗材庫存" WHERE "品號" = %s;',
                    (clean_id,),
                )
                existing = cur.fetchone()
                if existing is None:
                    raise ItemNotFoundError(f"找不到品號「{clean_id}」。")

                raise InsufficientStockError(
                    f"庫存不足！品項「{existing['品名']}（{clean_id}）」目前僅剩 "
                    f"{existing['現有庫存']} {existing['單位']}，無法領用 {qty} {existing['單位']}。"
                )

        if conn is not None:
            return _execute(conn)

        with self.connect() as managed_conn:
            with managed_conn.transaction():
                return _execute(managed_conn)

    def add_item(
        self,
        item: ConsumableItem,
        conn: psycopg.Connection[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """S4：新增耗材資料，品號重複時拒絕新增。"""
        insert_sql = """
            INSERT INTO public."耗材庫存" (
                "品號", "品名", "規格", "類別", "單位",
                "單價", "現有庫存", "安全庫存", "存放位置", "最後盤點日"
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING "品號", "品名", "現有庫存", "存放位置";
        """
        params = (
            item.item_id,
            item.name,
            item.spec,
            item.category,
            item.unit,
            item.unit_price,
            item.current_stock,
            item.safety_stock,
            item.location,
            item.last_checked_on,
        )

        def _execute(active_conn: psycopg.Connection[dict[str, Any]]) -> dict[str, Any]:
            try:
                with active_conn.transaction():
                    with active_conn.cursor() as cur:
                        cur.execute(insert_sql, params)
                        row = cur.fetchone()
                        assert row is not None
                        return row
            except errors.UniqueViolation as exc:
                raise DuplicateItemError(
                    f"品號「{item.item_id}」已存在，不能重複新增。"
                ) from exc
            except errors.CheckViolation as exc:
                raise ValidationError(f"資料不符合資料庫欄位規範：{exc}") from exc

        if conn is not None:
            return _execute(conn)

        with self.connect() as managed_conn:
            with managed_conn.transaction():
                return _execute(managed_conn)

    def delete_item(
        self,
        item_id: str,
        conn: psycopg.Connection[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """S4：依唯一品號刪除指定那一筆耗材資料。"""
        clean_id = item_id.strip()
        if not clean_id:
            raise ValidationError("請先選擇要刪除的耗材品號。")

        delete_sql = """
            DELETE FROM public."耗材庫存"
            WHERE "品號" = %s
            RETURNING "品號", "品名";
        """

        def _execute(active_conn: psycopg.Connection[dict[str, Any]]) -> dict[str, Any]:
            with active_conn.cursor() as cur:
                cur.execute(delete_sql, (clean_id,))
                deleted = cur.fetchone()
                if deleted is None:
                    raise ItemNotFoundError(f"找不到品號「{clean_id}」，無法刪除。")
                return deleted

        if conn is not None:
            return _execute(conn)

        with self.connect() as managed_conn:
            with managed_conn.transaction():
                return _execute(managed_conn)

    def get_inventory_summary(
        self, conn: psycopg.Connection[dict[str, Any]] | None = None
    ) -> dict[str, int]:
        """S5：計算目前庫存總金額（SUM(單價 * 現有庫存)）及品項統計。"""
        sql = """
            SELECT
                COALESCE(SUM("單價"::bigint * "現有庫存"), 0)::bigint AS total_amount,
                COUNT(*)::integer AS total_items,
                COALESCE(SUM(CASE WHEN "現有庫存" <= "安全庫存" THEN 1 ELSE 0 END), 0)::integer AS low_stock_count
            FROM public."耗材庫存";
        """
        if conn is not None:
            with conn.cursor() as cur:
                cur.execute(sql)
                row = cur.fetchone()
                assert row is not None
                return dict(row)
        with self.connect() as managed_conn:
            with managed_conn.cursor() as cur:
                cur.execute(sql)
                row = cur.fetchone()
                assert row is not None
                return dict(row)
