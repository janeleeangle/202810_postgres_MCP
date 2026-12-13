---
trigger: always_on
---

# 專案工作與資料庫連線規則

1. **目前工作目錄**：本專案目前的工作目錄為專案根目錄下的 `12_13` 資料夾（`12_13/`）。新增或尋找本次課程相關檔案時，請優先以此目錄為準。
2. **PostgreSQL 伺服器連線**：當提到 `postgres` 的 server 時，請連線並使用 MCP 伺服器 **`raspberry-postgres`**（對應目前環境中的 MCP 設定名稱）。
3. **Python 連線 `raspberry-postgres` 規範與注意事項**：
   - **使用套件與執行方式**：使用已安裝於 `.venv` 的 **`psycopg`（v3）** 與 **`python-dotenv`**；執行腳本時請使用 `uv run <script.py>`。
   - **設定檔隔離（重要）**：專案根目錄的 `.env` 為 **Supabase** 設定，連線樹莓派 PostgreSQL 時**必須明確讀取 `12_13/.env`**（使用 `override=True`），切勿自動往上層目錄尋找 `.env`。
   - **連線參數範本**：參考 `12_13/.env.example`（`.env` 已在 `.gitignore` 中，切勿將真實密碼寫死在程式碼或提交至 Git）：
     - `PGHOST=pi5jane0104`
     - `PGPORT=5432`
     - `PGDATABASE=postgres`
     - `PGUSER` / `PGPASSWORD`：填入真實帳號密碼
     - `PGSSLMODE=prefer`
   - **標準連線寫法**（可參考 `12_13/test_postgres_connection.py`）：
     ```python
     import os
     from pathlib import Path
     import psycopg
     from dotenv import load_dotenv
     from psycopg.rows import dict_row

     ENV_FILE = Path(__file__).resolve().parent / ".env"
     load_dotenv(dotenv_path=ENV_FILE, override=True)

     with psycopg.connect(
         host=os.getenv("PGHOST", "").strip(),
         port=os.getenv("PGPORT", "5432").strip() or "5432",
         dbname=os.getenv("PGDATABASE", "postgres").strip() or "postgres",
         user=os.getenv("PGUSER", "").strip(),
         password=os.getenv("PGPASSWORD", ""),
         sslmode=os.getenv("PGSSLMODE", "prefer").strip() or "prefer",
         connect_timeout=10,
         row_factory=dict_row,
     ) as conn:
         with conn.cursor() as cur:
             cur.execute("SELECT current_database(), current_user, version();")
             print(cur.fetchone())
     ```
   - **錯誤處理建議**：連線前先檢查 `.env` 是否存在且非 `[YOUR-...]` 範本預設值；捕捉 `psycopg.Error` 以利除錯。
