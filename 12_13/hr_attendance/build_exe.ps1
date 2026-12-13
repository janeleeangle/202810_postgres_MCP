# 一鍵打包 PulseHR 為 Windows 執行檔（dist/PulseHR/PulseHR.exe）
# 執行方式（於專案根目錄）：
#   .\12_13\hr_attendance\build_exe.ps1

$ErrorActionPreference = "Stop"

$RootDir = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $RootDir

Write-Host "開始使用 PyInstaller 打包 PulseHR..." -ForegroundColor Cyan

uv run pyinstaller `
    --noconfirm `
    --clean `
    --onedir `
    --windowed `
    --name PulseHR `
    --paths "12_13/hr_attendance" `
    --collect-all psycopg_binary `
    --collect-all tzdata `
    "12_13/hr_attendance/main.py"

$OutDir = Join-Path $RootDir "dist\PulseHR"
Copy-Item "12_13\.env.example" (Join-Path $OutDir ".env.example") -Force

$ReadmeContent = @"
PulseHR 人資出勤分析平台 — 使用說明
=====================================

1. 首次使用設定
   - 將同資料夾內的 `.env.example` 複製並重新命名為 `.env`
   - 使用記事本開啟 `.env`，填入真實的資料庫連線資訊：
       PGHOST=pi5jane0104   （若區網無法解析主機名稱，請改填區網 IP）
       PGPORT=5432
       PGDATABASE=postgres
       PGUSER=<帳號>
       PGPASSWORD=<密碼>
       PGSSLMODE=prefer

2. 啟動程式
   - 直接雙擊 `PulseHR.exe` 即可開啟（免安裝 Python）

3. 資安提醒
   - 請勿將含真實密碼的 `.env` 隨意公開上傳或提交至 Git。
"@

Set-Content -Path (Join-Path $OutDir "使用說明.txt") -Value $ReadmeContent -Encoding UTF8

Write-Host ""
Write-Host "打包完成！輸出路徑：$OutDir\PulseHR.exe" -ForegroundColor Green
