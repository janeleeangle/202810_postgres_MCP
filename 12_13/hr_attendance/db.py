"""PostgreSQL 資料存取層（對應 raspberry-postgres 之 public."員工主檔" 與 public."打卡紀錄"）。

設定檔隔離規範：
    本模組明確讀取 12_13/.env（override=True），絕不往上層目錄誤讀 Supabase 設定。
"""

from __future__ import annotations

import os
import sys
from datetime import date, time
from pathlib import Path
from typing import Any

import psycopg
from dotenv import load_dotenv
from psycopg import errors
from psycopg.rows import dict_row


def _resolve_env_file() -> Path:
    """決定 .env 讀取路徑：
    - PyInstaller 打包後（sys.frozen=True）：讀取 PulseHR.exe 同層目錄的 .env
    - 開發環境：明確讀取 12_13/.env（絕不往上層誤讀 Supabase 設定）
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / ".env"
    return Path(__file__).resolve().parent.parent / ".env"


ENV_FILE = _resolve_env_file()

DEFAULT_DEPARTMENTS: tuple[str, ...] = (
    "業務發展部",
    "資訊技術部",
    "行銷企劃部",
    "管理行政部",
)


class AttendanceDBError(Exception):
    """資料庫操作與業務規則錯誤基底類別。"""


class DuplicateEmployeeError(AttendanceDBError):
    """員工編號重複（違反主鍵唯一性）。"""


class ValidationError(AttendanceDBError):
    """輸入資料驗證錯誤。"""


def load_local_env() -> Path:
    """載入外部 .env 設定檔。"""
    env_path = _resolve_env_file()
    if not env_path.is_file():
        hint = (
            "請將 .env.example 複製為 .env，並填入真實的 PGHOST / PGUSER / PGPASSWORD。"
            if getattr(sys, "frozen", False)
            else "請確認 12_13/.env 已建立並填入真實連線資訊。"
        )
        raise AttendanceDBError(f"找不到設定檔：{env_path}\n{hint}")
    load_dotenv(dotenv_path=env_path, override=True)
    return env_path


def get_connection_info() -> dict[str, str]:
    """回傳目前設定檔中的非敏感連線摘要（供介面顯示狀態）。"""
    try:
        load_local_env()
    except AttendanceDBError:
        return {"host": "未設定", "port": "-", "database": "-"}
    return {
        "host": os.getenv("PGHOST", "").strip() or "未設定",
        "port": os.getenv("PGPORT", "5432").strip() or "5432",
        "database": os.getenv("PGDATABASE", "postgres").strip() or "postgres",
    }


def _connect() -> psycopg.Connection[dict[str, Any]]:
    """建立連往 raspberry-postgres 的 psycopg v3 連線。"""
    load_local_env()
    host = os.getenv("PGHOST", "").strip()
    port = os.getenv("PGPORT", "5432").strip() or "5432"
    dbname = os.getenv("PGDATABASE", "postgres").strip() or "postgres"
    user = os.getenv("PGUSER", "").strip()
    password = os.getenv("PGPASSWORD", "")
    sslmode = os.getenv("PGSSLMODE", "prefer").strip() or "prefer"

    if not host or not user or not password or "[YOUR-" in user or "[YOUR-" in password:
        raise AttendanceDBError(
            "12_13/.env 設定不完整或仍為範本預設值，請檢查 PGHOST / PGUSER / PGPASSWORD。"
        )

    try:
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
    except psycopg.Error as exc:
        raise AttendanceDBError(f"無法連線至 PostgreSQL 伺服器：{exc}") from exc


def _escape_like(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class AttendanceRepository:
    """封裝人資出勤系統 S1～S5 與儀表板統計查詢。"""

    def ping(self) -> dict[str, Any]:
        """測試資料庫連線並回傳伺服器摘要。"""
        with _connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT
                        current_database() AS database_name,
                        current_user AS user_name,
                        version() AS pg_version;
                    """
                )
                row = cur.fetchone()
                assert row is not None
                return dict(row)

    def get_dashboard_summary(self) -> dict[str, Any]:
        """取得總覽儀表板 KPI 指標。"""
        sql = """
            WITH punch_stats AS (
                SELECT
                    COUNT(*)::int AS total_punches,
                    COALESCE(SUM(CASE WHEN "上班打卡" > TIME '09:00:00' THEN 1 ELSE 0 END), 0)::int AS late_count,
                    COALESCE(SUM(CASE WHEN "上班打卡" IS NULL OR "下班打卡" IS NULL THEN 1 ELSE 0 END), 0)::int AS missing_count,
                    COALESCE(SUM(
                        CASE
                            WHEN "上班打卡" IS NOT NULL
                             AND "下班打卡" IS NOT NULL
                             AND "上班打卡" <= TIME '09:00:00'
                            THEN 1 ELSE 0
                        END
                    ), 0)::int AS normal_count,
                    MIN("日期") AS min_date,
                    MAX("日期") AS max_date
                FROM public."打卡紀錄"
            ),
            emp_stats AS (
                SELECT
                    COUNT(*)::int AS total_employees,
                    COUNT(DISTINCT "部門")::int AS total_departments
                FROM public."員工主檔"
            ),
            never_punched AS (
                SELECT COUNT(*)::int AS never_punched_count
                FROM public."員工主檔" e
                LEFT JOIN public."打卡紀錄" a ON e."員工編號" = a."員工編號"
                WHERE a."員工編號" IS NULL
            )
            SELECT
                e.total_employees,
                e.total_departments,
                p.total_punches,
                p.normal_count,
                p.late_count,
                p.missing_count,
                n.never_punched_count,
                p.min_date,
                p.max_date
            FROM emp_stats e, punch_stats p, never_punched n;
        """
        with _connect() as conn:
            with conn.cursor() as cur:
                cur.execute(sql)
                row = cur.fetchone()
                assert row is not None
                return dict(row)

    def get_daily_stats(self) -> list[dict[str, Any]]:
        """取得每日正常、遲到、漏打卡統計（供堆疊長條圖使用）。"""
        sql = """
            SELECT
                "日期" AS work_date,
                COUNT(*)::int AS total,
                SUM(
                    CASE
                        WHEN "上班打卡" IS NOT NULL
                         AND "下班打卡" IS NOT NULL
                         AND "上班打卡" <= TIME '09:00:00'
                        THEN 1 ELSE 0
                    END
                )::int AS normal_count,
                SUM(CASE WHEN "上班打卡" > TIME '09:00:00' THEN 1 ELSE 0 END)::int AS late_count,
                SUM(CASE WHEN "上班打卡" IS NULL OR "下班打卡" IS NULL THEN 1 ELSE 0 END)::int AS missing_count
            FROM public."打卡紀錄"
            GROUP BY "日期"
            ORDER BY "日期" ASC;
        """
        with _connect() as conn:
            with conn.cursor() as cur:
                cur.execute(sql)
                return [dict(r) for r in cur.fetchall()]

    def get_department_stats(self) -> list[dict[str, Any]]:
        """取得各部門人數與出勤異常統計。"""
        sql = """
            SELECT
                e."部門" AS dept,
                COUNT(DISTINCT e."員工編號")::int AS emp_count,
                COUNT(a."編號")::int AS punch_count,
                COALESCE(SUM(CASE WHEN a."上班打卡" > TIME '09:00:00' THEN 1 ELSE 0 END), 0)::int AS late_count,
                COALESCE(SUM(
                    CASE
                        WHEN a."編號" IS NOT NULL
                         AND (a."上班打卡" IS NULL OR a."下班打卡" IS NULL)
                        THEN 1 ELSE 0
                    END
                ), 0)::int AS missing_count
            FROM public."員工主檔" e
            LEFT JOIN public."打卡紀錄" a ON e."員工編號" = a."員工編號"
            GROUP BY e."部門"
            ORDER BY emp_count DESC, e."部門" ASC;
        """
        with _connect() as conn:
            with conn.cursor() as cur:
                cur.execute(sql)
                return [dict(r) for r in cur.fetchall()]

    def get_recent_alerts(self, limit: int = 8) -> list[dict[str, Any]]:
        """取得最新出勤異常紀錄（遲到或漏打卡）。"""
        sql = """
            SELECT
                a."編號" AS record_id,
                e."員工編號" AS emp_id,
                e."姓名" AS name,
                e."部門" AS dept,
                a."日期" AS work_date,
                a."上班打卡" AS clock_in,
                a."下班打卡" AS clock_out,
                CASE
                    WHEN a."上班打卡" IS NULL THEN '漏打上班'
                    WHEN a."下班打卡" IS NULL THEN '漏打下班'
                    WHEN a."上班打卡" > TIME '09:00:00' THEN '遲到'
                    ELSE '正常'
                END AS status
            FROM public."打卡紀錄" a
            JOIN public."員工主檔" e ON e."員工編號" = a."員工編號"
            WHERE a."上班打卡" IS NULL
               OR a."下班打卡" IS NULL
               OR a."上班打卡" > TIME '09:00:00'
            ORDER BY a."日期" DESC, e."員工編號" ASC
            LIMIT %s;
        """
        with _connect() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (limit,))
                return [dict(r) for r in cur.fetchall()]

    def get_all_departments(self) -> list[str]:
        """取得所有現有部門清單（合併預設部門以利調動或新增）。"""
        sql = 'SELECT DISTINCT "部門" AS dept FROM public."員工主檔" ORDER BY "部門" ASC;'
        with _connect() as conn:
            with conn.cursor() as cur:
                cur.execute(sql)
                existing = [str(r["dept"]) for r in cur.fetchall() if r["dept"]]
        merged = list(dict.fromkeys([*existing, *DEFAULT_DEPARTMENTS]))
        return merged

    def get_all_employees(self) -> list[dict[str, Any]]:
        """取得所有員工清單及其打卡筆數。"""
        sql = """
            SELECT
                e."員工編號" AS emp_id,
                e."姓名" AS name,
                e."部門" AS dept,
                e."職稱" AS title,
                COUNT(a."編號")::int AS punch_count,
                COALESCE(SUM(CASE WHEN a."上班打卡" > TIME '09:00:00' THEN 1 ELSE 0 END), 0)::int AS late_count,
                COALESCE(SUM(
                    CASE
                        WHEN a."編號" IS NOT NULL
                         AND (a."上班打卡" IS NULL OR a."下班打卡" IS NULL)
                        THEN 1 ELSE 0
                    END
                ), 0)::int AS missing_count
            FROM public."員工主檔" e
            LEFT JOIN public."打卡紀錄" a ON e."員工編號" = a."員工編號"
            GROUP BY e."員工編號", e."姓名", e."部門", e."職稱"
            ORDER BY e."員工編號" ASC;
        """
        with _connect() as conn:
            with conn.cursor() as cur:
                cur.execute(sql)
                return [dict(r) for r in cur.fetchall()]

    # -------------------- 統計報表（部門 / 員工） --------------------
    def get_statistics_overview(self) -> dict[str, Any]:
        """取得統計報表頂部彙總 KPI（含總遲到分鐘與平均工時）。"""
        sql = """
            SELECT
                COUNT(*)::int AS total_punches,
                COALESCE(SUM(
                    CASE
                        WHEN "上班打卡" IS NOT NULL
                         AND "下班打卡" IS NOT NULL
                         AND "上班打卡" <= TIME '09:00:00'
                        THEN 1 ELSE 0
                    END
                ), 0)::int AS normal_count,
                COALESCE(SUM(CASE WHEN "上班打卡" > TIME '09:00:00' THEN 1 ELSE 0 END), 0)::int AS late_count,
                COALESCE(SUM(CASE WHEN "上班打卡" IS NULL OR "下班打卡" IS NULL THEN 1 ELSE 0 END), 0)::int AS missing_count,
                COALESCE(SUM(
                    CASE
                        WHEN "上班打卡" IS NOT NULL AND "上班打卡" > TIME '09:00:00'
                        THEN ROUND(EXTRACT(EPOCH FROM ("上班打卡" - TIME '09:00:00')) / 60)
                        ELSE 0
                    END
                ), 0)::int AS total_late_minutes,
                ROUND(COALESCE(AVG(
                    CASE
                        WHEN "上班打卡" IS NOT NULL AND "下班打卡" IS NOT NULL
                        THEN EXTRACT(EPOCH FROM ("下班打卡" - "上班打卡")) / 3600.0
                        ELSE NULL
                    END
                ), 0)::numeric, 2)::float AS avg_work_hours
            FROM public."打卡紀錄";
        """
        with _connect() as conn:
            with conn.cursor() as cur:
                cur.execute(sql)
                row = cur.fetchone()
                assert row is not None
                return dict(row)

    def get_department_summary_table(self) -> list[dict[str, Any]]:
        """依部門彙總人數、打卡次數、正常、遲到、漏打、總遲到分鐘、平均工時與準時率。"""
        sql = """
            SELECT
                e."部門" AS dept,
                COUNT(DISTINCT e."員工編號")::int AS emp_count,
                COUNT(a."編號")::int AS total_punches,
                COALESCE(SUM(
                    CASE
                        WHEN a."編號" IS NOT NULL
                         AND a."上班打卡" IS NOT NULL
                         AND a."下班打卡" IS NOT NULL
                         AND a."上班打卡" <= TIME '09:00:00'
                        THEN 1 ELSE 0
                    END
                ), 0)::int AS normal_count,
                COALESCE(SUM(CASE WHEN a."上班打卡" > TIME '09:00:00' THEN 1 ELSE 0 END), 0)::int AS late_count,
                COALESCE(SUM(
                    CASE
                        WHEN a."編號" IS NOT NULL
                         AND (a."上班打卡" IS NULL OR a."下班打卡" IS NULL)
                        THEN 1 ELSE 0
                    END
                ), 0)::int AS missing_count,
                COALESCE(SUM(
                    CASE
                        WHEN a."上班打卡" IS NOT NULL AND a."上班打卡" > TIME '09:00:00'
                        THEN ROUND(EXTRACT(EPOCH FROM (a."上班打卡" - TIME '09:00:00')) / 60)
                        ELSE 0
                    END
                ), 0)::int AS total_late_minutes,
                ROUND(COALESCE(AVG(
                    CASE
                        WHEN a."上班打卡" IS NOT NULL AND a."下班打卡" IS NOT NULL
                        THEN EXTRACT(EPOCH FROM (a."下班打卡" - a."上班打卡")) / 3600.0
                        ELSE NULL
                    END
                ), 0)::numeric, 2)::float AS avg_work_hours
            FROM public."員工主檔" e
            LEFT JOIN public."打卡紀錄" a ON e."員工編號" = a."員工編號"
            GROUP BY e."部門"
            ORDER BY total_punches DESC, e."部門" ASC;
        """
        with _connect() as conn:
            with conn.cursor() as cur:
                cur.execute(sql)
                return [dict(r) for r in cur.fetchall()]

    def get_employee_summary_table(self) -> list[dict[str, Any]]:
        """依員工彙總打卡次數、正常、遲到、漏打、總遲到分鐘與平均工時。"""
        sql = """
            SELECT
                e."員工編號" AS emp_id,
                e."姓名" AS name,
                e."部門" AS dept,
                e."職稱" AS title,
                COUNT(a."編號")::int AS total_punches,
                COALESCE(SUM(
                    CASE
                        WHEN a."編號" IS NOT NULL
                         AND a."上班打卡" IS NOT NULL
                         AND a."下班打卡" IS NOT NULL
                         AND a."上班打卡" <= TIME '09:00:00'
                        THEN 1 ELSE 0
                    END
                ), 0)::int AS normal_count,
                COALESCE(SUM(CASE WHEN a."上班打卡" > TIME '09:00:00' THEN 1 ELSE 0 END), 0)::int AS late_count,
                COALESCE(SUM(
                    CASE
                        WHEN a."編號" IS NOT NULL
                         AND (a."上班打卡" IS NULL OR a."下班打卡" IS NULL)
                        THEN 1 ELSE 0
                    END
                ), 0)::int AS missing_count,
                COALESCE(SUM(
                    CASE
                        WHEN a."上班打卡" IS NOT NULL AND a."上班打卡" > TIME '09:00:00'
                        THEN ROUND(EXTRACT(EPOCH FROM (a."上班打卡" - TIME '09:00:00')) / 60)
                        ELSE 0
                    END
                ), 0)::int AS total_late_minutes,
                ROUND(COALESCE(AVG(
                    CASE
                        WHEN a."上班打卡" IS NOT NULL AND a."下班打卡" IS NOT NULL
                        THEN EXTRACT(EPOCH FROM (a."下班打卡" - a."上班打卡")) / 3600.0
                        ELSE NULL
                    END
                ), 0)::numeric, 2)::float AS avg_work_hours
            FROM public."員工主檔" e
            LEFT JOIN public."打卡紀錄" a ON e."員工編號" = a."員工編號"
            GROUP BY e."員工編號", e."姓名", e."部門", e."職稱"
            ORDER BY e."員工編號" ASC;
        """
        with _connect() as conn:
            with conn.cursor() as cur:
                cur.execute(sql)
                return [dict(r) for r in cur.fetchall()]

    # -------------------- S1：員工打卡查詢 --------------------
    def search_employee_attendance(self, keyword: str = "") -> list[dict[str, Any]]:
        """S1：依員工姓名或編號查詢打卡明細與所屬部門，日期由早到晚排序。"""
        clean_kw = keyword.strip()
        base_sql = """
            SELECT
                a."編號" AS record_id,
                e."員工編號" AS emp_id,
                e."姓名" AS name,
                e."部門" AS dept,
                e."職稱" AS title,
                a."日期" AS work_date,
                a."上班打卡" AS clock_in,
                a."下班打卡" AS clock_out,
                CASE
                    WHEN a."上班打卡" IS NULL THEN '漏打上班'
                    WHEN a."下班打卡" IS NULL THEN '漏打下班'
                    WHEN a."上班打卡" > TIME '09:00:00' THEN '遲到'
                    ELSE '正常'
                END AS status,
                CASE
                    WHEN a."上班打卡" IS NOT NULL AND a."上班打卡" > TIME '09:00:00'
                    THEN ROUND(EXTRACT(EPOCH FROM (a."上班打卡" - TIME '09:00:00')) / 60)::int
                    ELSE 0
                END AS late_minutes
            FROM public."打卡紀錄" a
            JOIN public."員工主檔" e ON e."員工編號" = a."員工編號"
        """
        if clean_kw:
            sql = (
                base_sql
                + """
                WHERE e."姓名" ILIKE %s ESCAPE '\\'
                   OR e."員工編號" ILIKE %s ESCAPE '\\'
                ORDER BY a."日期" ASC, e."員工編號" ASC;
                """
            )
            like_val = f"%{_escape_like(clean_kw)}%"
            params: tuple[Any, ...] = (like_val, like_val)
        else:
            sql = base_sql + ' ORDER BY a."日期" ASC, e."員工編號" ASC;'
            params = ()

        with _connect() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                return [dict(r) for r in cur.fetchall()]

    # -------------------- S2：遲到名單 --------------------
    def get_late_records(self) -> list[dict[str, Any]]:
        """S2：上班打卡晚於 09:00:00 的紀錄（09:00 整不算遲到）。"""
        sql = """
            SELECT
                a."編號" AS record_id,
                e."員工編號" AS emp_id,
                e."姓名" AS name,
                e."部門" AS dept,
                e."職稱" AS title,
                a."日期" AS work_date,
                a."上班打卡" AS clock_in,
                a."下班打卡" AS clock_out,
                ROUND(EXTRACT(EPOCH FROM (a."上班打卡" - TIME '09:00:00')) / 60)::int AS late_minutes
            FROM public."打卡紀錄" a
            JOIN public."員工主檔" e ON e."員工編號" = a."員工編號"
            WHERE a."上班打卡" > TIME '09:00:00'
            ORDER BY a."日期" ASC, late_minutes DESC, e."員工編號" ASC;
        """
        with _connect() as conn:
            with conn.cursor() as cur:
                cur.execute(sql)
                return [dict(r) for r in cur.fetchall()]

    # -------------------- S3：忘記打卡紀錄 --------------------
    def get_missing_punch_records(self) -> list[dict[str, Any]]:
        """S3：上班或下班打卡空白的紀錄全部列出。"""
        sql = """
            SELECT
                a."編號" AS record_id,
                e."員工編號" AS emp_id,
                e."姓名" AS name,
                e."部門" AS dept,
                e."職稱" AS title,
                a."日期" AS work_date,
                a."上班打卡" AS clock_in,
                a."下班打卡" AS clock_out,
                CASE
                    WHEN a."上班打卡" IS NULL AND a."下班打卡" IS NULL THEN '全漏打'
                    WHEN a."上班打卡" IS NULL THEN '漏打上班'
                    ELSE '漏打下班'
                END AS missing_type
            FROM public."打卡紀錄" a
            JOIN public."員工主檔" e ON e."員工編號" = a."員工編號"
            WHERE a."上班打卡" IS NULL
               OR a."下班打卡" IS NULL
            ORDER BY a."日期" ASC, e."員工編號" ASC;
        """
        with _connect() as conn:
            with conn.cursor() as cur:
                cur.execute(sql)
                return [dict(r) for r in cur.fetchall()]

    def update_punch_times(
        self,
        record_id: int,
        clock_in: time | None,
        clock_out: time | None,
    ) -> dict[str, Any]:
        """補登 / 修改單筆打卡時間，資料庫 CHECK 約束會確保下班晚於上班。"""
        if clock_in is not None and clock_out is not None and clock_out <= clock_in:
            raise ValidationError("下班打卡時間必須晚於上班打卡時間。")
        sql = """
            UPDATE public."打卡紀錄"
            SET "上班打卡" = %s,
                "下班打卡" = %s
            WHERE "編號" = %s
            RETURNING "編號" AS record_id, "員工編號" AS emp_id, "日期" AS work_date,
                      "上班打卡" AS clock_in, "下班打卡" AS clock_out;
        """
        try:
            with _connect() as conn:
                with conn.transaction():
                    with conn.cursor() as cur:
                        cur.execute(sql, (clock_in, clock_out, record_id))
                        row = cur.fetchone()
                        if row is None:
                            raise AttendanceDBError("找不到指定的打卡紀錄。")
                        return dict(row)
        except errors.CheckViolation as exc:
            raise ValidationError("違反打卡順序限制：下班打卡必須晚於上班打卡。") from exc
        except psycopg.Error as exc:
            raise AttendanceDBError(f"更新打卡時間失敗：{exc}") from exc

    # -------------------- S4：員工調部門 --------------------
    def transfer_employee_department(self, emp_id: str, new_dept: str) -> dict[str, Any]:
        """S4：僅修改一次員工主檔部門，該員工所有打卡紀錄自動同步顯示新部門。"""
        clean_id = emp_id.strip()
        clean_dept = new_dept.strip()
        if not clean_id:
            raise ValidationError("請先選擇要調動部門的員工。")
        if not clean_dept:
            raise ValidationError("部門名稱不可為空白。")
        if len(clean_dept) > 50:
            raise ValidationError("部門名稱不可超過 50 字元。")

        sql = """
            UPDATE public."員工主檔"
            SET "部門" = %s
            WHERE "員工編號" = %s
            RETURNING "員工編號" AS emp_id, "姓名" AS name, "部門" AS dept, "職稱" AS title;
        """
        try:
            with _connect() as conn:
                with conn.transaction():
                    with conn.cursor() as cur:
                        cur.execute(sql, (clean_dept, clean_id))
                        row = cur.fetchone()
                        if row is None:
                            raise AttendanceDBError(f"找不到員工編號「{clean_id}」。")
                        return dict(row)
        except psycopg.Error as exc:
            raise AttendanceDBError(f"更新部門失敗：{exc}") from exc

    # -------------------- S5：新進員工與未打卡名單 --------------------
    def get_employees_without_punches(self) -> list[dict[str, Any]]:
        """S5：列出完全沒有打卡紀錄的員工。"""
        sql = """
            SELECT
                e."員工編號" AS emp_id,
                e."姓名" AS name,
                e."部門" AS dept,
                e."職稱" AS title
            FROM public."員工主檔" e
            LEFT JOIN public."打卡紀錄" a ON e."員工編號" = a."員工編號"
            WHERE a."員工編號" IS NULL
            ORDER BY e."員工編號" ASC;
        """
        with _connect() as conn:
            with conn.cursor() as cur:
                cur.execute(sql)
                return [dict(r) for r in cur.fetchall()]

    def add_employee(
        self,
        emp_id: str,
        name: str,
        dept: str,
        title: str,
    ) -> dict[str, Any]:
        """S5：新增新進員工至員工主檔（即使尚未打卡也可登記）。"""
        clean_id = emp_id.strip().upper()
        clean_name = name.strip()
        clean_dept = dept.strip()
        clean_title = title.strip()

        if not clean_id:
            raise ValidationError("「員工編號」為必填欄位（例如 E07）。")
        if len(clean_id) > 10:
            raise ValidationError("「員工編號」長度不可超過 10 字元。")
        if not clean_name:
            raise ValidationError("「姓名」為必填欄位。")
        if not clean_dept:
            raise ValidationError("「部門」為必填欄位。")
        if not clean_title:
            raise ValidationError("「職稱」為必填欄位。")

        sql = """
            INSERT INTO public."員工主檔" ("員工編號", "姓名", "部門", "職稱")
            VALUES (%s, %s, %s, %s)
            RETURNING "員工編號" AS emp_id, "姓名" AS name, "部門" AS dept, "職稱" AS title;
        """
        try:
            with _connect() as conn:
                with conn.transaction():
                    with conn.cursor() as cur:
                        cur.execute(sql, (clean_id, clean_name, clean_dept, clean_title))
                        row = cur.fetchone()
                        assert row is not None
                        return dict(row)
        except errors.UniqueViolation as exc:
            raise DuplicateEmployeeError(f"員工編號「{clean_id}」已存在，無法重複新增。") from exc
        except psycopg.Error as exc:
            raise AttendanceDBError(f"新增員工失敗：{exc}") from exc

    def delete_employee_without_punches(self, emp_id: str) -> dict[str, Any]:
        """安全刪除沒有任何打卡紀錄的員工（方便移除測試資料）。"""
        clean_id = emp_id.strip()
        if not clean_id:
            raise ValidationError("請先選擇要刪除的員工。")
        sql = """
            DELETE FROM public."員工主檔"
            WHERE "員工編號" = %s
            RETURNING "員工編號" AS emp_id, "姓名" AS name;
        """
        try:
            with _connect() as conn:
                with conn.transaction():
                    with conn.cursor() as cur:
                        cur.execute(sql, (clean_id,))
                        row = cur.fetchone()
                        if row is None:
                            raise AttendanceDBError(f"找不到員工編號「{clean_id}」。")
                        return dict(row)
        except errors.ForeignKeyViolation as exc:
            raise ValidationError(
                f"員工「{clean_id}」已有打卡紀錄，為維護資料完整性無法刪除。"
            ) from exc
        except psycopg.Error as exc:
            raise AttendanceDBError(f"刪除員工失敗：{exc}") from exc


def format_date(val: date | str | None) -> str:
    if val is None:
        return "—"
    if isinstance(val, date):
        return val.isoformat()
    return str(val)


def format_time(val: time | str | None) -> str:
    if val is None:
        return "—"
    if isinstance(val, time):
        return val.strftime("%H:%M:%S")
    return str(val)
