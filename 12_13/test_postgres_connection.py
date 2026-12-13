"""樹莓派 PostgreSQL 連線測試程式（使用 psycopg 3 + python-dotenv）。

執行方式（於專案根目錄）：
    uv run 12_13/test_postgres_connection.py

設定說明：
    請先複製 12_13/.env.example 為 12_13/.env，並填入真實的 PGUSER / PGPASSWORD。
    本程式僅讀取 12_13/.env，避免誤讀專案根目錄的 Supabase .env 設定。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

ENV_FILE = Path(__file__).resolve().parent / ".env"


def load_local_env() -> Path:
    """載入 12_13/.env 設定檔。"""
    if not ENV_FILE.is_file():
        raise FileNotFoundError(
            f"找不到設定檔：{ENV_FILE}\n"
            "請先複製 12_13/.env.example 為 12_13/.env，並填入真實帳號與密碼。"
        )
    # 使用 override=True，確保以 12_13/.env 為準
    load_dotenv(dotenv_path=ENV_FILE, override=True)
    return ENV_FILE


def connect_postgres() -> psycopg.Connection[dict[str, Any]]:
    """依據環境變數建立 PostgreSQL 連線。"""
    host = os.getenv("PGHOST", "").strip()
    port = os.getenv("PGPORT", "5432").strip() or "5432"
    dbname = os.getenv("PGDATABASE", "postgres").strip() or "postgres"
    user = os.getenv("PGUSER", "").strip()
    password = os.getenv("PGPASSWORD", "")
    sslmode = os.getenv("PGSSLMODE", "prefer").strip() or "prefer"

    if host and user and password and "[YOUR-" not in user and "[YOUR-" not in password:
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

    database_url = os.getenv("DATABASE_URL", "").strip()
    if database_url and "[YOUR-" not in database_url:
        return psycopg.connect(
            database_url,
            sslmode=sslmode,
            connect_timeout=10,
            row_factory=dict_row,
        )

    raise ValueError(
        "連線設定不完整或仍為範本預設值，請確認 12_13/.env 的 PGHOST / PGUSER / PGPASSWORD。"
    )


def run_connection_test() -> int:
    """執行基本連線測試：查詢伺服器資訊並列出 public schema 資料表。"""
    try:
        env_path = load_local_env()
        print(f"已載入設定檔：{env_path}")

        with connect_postgres() as conn:
            with conn.cursor() as cur:
                # 測試 1：查詢基本連線資訊
                cur.execute(
                    """
                    SELECT
                        current_database() AS database_name,
                        current_user AS user_name,
                        inet_server_addr()::text AS server_ip,
                        inet_server_port() AS server_port,
                        version() AS pg_version;
                    """
                )
                info = cur.fetchone()
                assert info is not None

                print("\n[測試 1] 連線成功！")
                print(f"  資料庫：{info['database_name']}")
                print(f"  使用者：{info['user_name']}")
                print(f"  伺服器：{info['server_ip']}:{info['server_port']}")
                print(f"  版本　：{info['pg_version']}")

                # 測試 2：查詢 public schema 所有資料表
                cur.execute(
                    """
                    SELECT table_name
                    FROM information_schema.tables
                    WHERE table_schema = 'public'
                      AND table_type = 'BASE TABLE'
                    ORDER BY table_name;
                    """
                )
                tables = [row["table_name"] for row in cur.fetchall()]

                print(f"\n[測試 2] public schema 資料表數量：{len(tables)}")
                for idx, name in enumerate(tables, start=1):
                    print(f"  {idx}. {name}")

        print("\n所有測試完成。")
        return 0

    except (FileNotFoundError, ValueError) as exc:
        print(f"[設定錯誤] {exc}", file=sys.stderr)
        return 1
    except psycopg.Error as exc:
        print(f"[資料庫連線錯誤] {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(run_connection_test())
