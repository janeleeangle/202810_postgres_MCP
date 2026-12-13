"""將 dist/PulseHR/使用者說明書.md 轉換為排版精美的 PulseHR_使用者說明書.pdf。

執行方式（於專案根目錄）：
    uv run 12_13/hr_attendance/export_manual_pdf.py
"""

from __future__ import annotations

import base64
import re
import subprocess
import sys
from pathlib import Path

import markdown

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
DIST_DIR = ROOT_DIR / "dist" / "PulseHR"
MD_FILE = DIST_DIR / "使用者說明書.md"
HTML_FILE = ROOT_DIR / "build" / "pulsehr_manual.html"
PDF_FILE = DIST_DIR / "PulseHR_使用者說明書.pdf"

BROWSER_CANDIDATES = [
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
]

PRINT_CSS = """
@page {
    size: A4;
    margin: 16mm 14mm 16mm 14mm;
    @bottom-center {
        content: "PulseHR 人資出勤分析平台 — 使用者說明書   |   第 " counter(page) " 頁 / 共 " counter(pages) " 頁";
        font-family: "Microsoft JhengHei UI", "Segoe UI", sans-serif;
        font-size: 9pt;
        color: #64748B;
    }
}

@page :first {
    margin: 0;
    @bottom-center {
        content: none;
    }
}

* {
    box-sizing: border-box;
}

body {
    font-family: "Microsoft JhengHei UI", "Segoe UI", "PingFang TC", sans-serif;
    font-size: 10.5pt;
    line-height: 1.65;
    color: #1E293B;
    margin: 0;
    padding: 0;
    background: #FFFFFF;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
}

/* Cover Page */
.cover {
    width: 210mm;
    height: 297mm;
    background: linear-gradient(155deg, #0F172A 0%, #1E293B 58%, #312E81 100%);
    color: #FFFFFF;
    padding: 36mm 24mm 26mm 24mm;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    page-break-after: always;
}

.cover-brand {
    display: flex;
    align-items: center;
    gap: 14px;
}

.cover-logo {
    width: 54px;
    height: 54px;
    border-radius: 14px;
    background: #4F46E5;
    color: #FFFFFF;
    font-size: 28px;
    font-weight: 900;
    display: flex;
    align-items: center;
    justify-content: center;
}

.cover-brand-text {
    font-size: 24px;
    font-weight: 800;
    letter-spacing: 0.6px;
}

.cover-brand-sub {
    font-size: 12px;
    color: #94A3B8;
    margin-top: 2px;
}

.cover-title-block {
    margin-top: 18mm;
}

.cover-pill {
    display: inline-block;
    background: rgba(79, 70, 229, 0.35);
    border: 1px solid rgba(129, 140, 248, 0.55);
    color: #C7D2FE;
    padding: 5px 14px;
    border-radius: 999px;
    font-size: 10pt;
    font-weight: 700;
    margin-bottom: 18px;
}

.cover h1 {
    font-size: 36pt;
    font-weight: 900;
    line-height: 1.2;
    margin: 0 0 16px 0;
    color: #FFFFFF;
    border: none;
    padding: 0;
}

.cover-desc {
    font-size: 13pt;
    color: #CBD5E1;
    max-width: 145mm;
    line-height: 1.7;
}

.cover-preview {
    margin-top: 14mm;
    background: rgba(255, 255, 255, 0.08);
    border: 1px solid rgba(255, 255, 255, 0.16);
    border-radius: 14px;
    padding: 10px;
}

.cover-preview img {
    width: 100%;
    border-radius: 8px;
    display: block;
    margin: 0;
    border: none;
    box-shadow: none;
}

.cover-footer {
    border-top: 1px solid rgba(148, 163, 184, 0.25);
    padding-top: 14px;
    display: flex;
    justify-content: space-between;
    font-size: 10pt;
    color: #94A3B8;
}

.cover-footer strong {
    color: #E2E8F0;
}

/* Main Content */
.content h1 {
    display: none;
}

.content h2 {
    font-size: 17pt;
    font-weight: 800;
    color: #0F172A;
    margin: 22px 0 10px 0;
    padding: 6px 0 6px 12px;
    border-left: 5px solid #4F46E5;
    background: #F8FAFC;
    border-radius: 0 8px 8px 0;
    page-break-after: avoid;
    break-after: avoid;
}

.content h3 {
    font-size: 13pt;
    font-weight: 800;
    color: #1E293B;
    margin: 18px 0 8px 0;
    padding-bottom: 4px;
    border-bottom: 1px solid #E2E8F0;
    page-break-after: avoid;
    break-after: avoid;
}

.content p {
    margin: 6px 0 10px 0;
}

.content ul, .content ol {
    margin: 6px 0 12px 0;
    padding-left: 22px;
}

.content li {
    margin-bottom: 5px;
}

.content hr {
    border: none;
    border-top: 1px dashed #CBD5E1;
    margin: 16px 0;
}

.content blockquote {
    margin: 10px 0 14px 0;
    padding: 10px 14px;
    background: #EEF2FF;
    border-left: 4px solid #4F46E5;
    border-radius: 0 10px 10px 0;
    color: #312E81;
    font-size: 9.8pt;
    break-inside: avoid;
}

.content blockquote p {
    margin: 3px 0;
}

.content code {
    font-family: "Consolas", "Microsoft JhengHei UI", monospace;
    background: #F1F5F9;
    color: #4338CA;
    padding: 1px 5px;
    border-radius: 4px;
    font-size: 9.5pt;
}

.content pre {
    background: #0F172A;
    color: #F8FAFC;
    padding: 12px 16px;
    border-radius: 10px;
    overflow: hidden;
    font-size: 9.5pt;
    line-height: 1.55;
    break-inside: avoid;
}

.content pre code {
    background: transparent;
    color: #E2E8F0;
    padding: 0;
}

.content table {
    width: 100%;
    border-collapse: collapse;
    margin: 10px 0 16px 0;
    font-size: 9.8pt;
    border-radius: 10px;
    overflow: hidden;
    border: 1px solid #E2E8F0;
    break-inside: avoid;
}

.content thead th {
    background: #0F172A;
    color: #FFFFFF;
    font-weight: 700;
    text-align: left;
    padding: 9px 11px;
}

.content tbody td {
    padding: 8px 11px;
    border-top: 1px solid #E2E8F0;
    vertical-align: top;
}

.content tbody tr:nth-child(even) {
    background: #F8FAFC;
}

.content img {
    display: block;
    width: 100%;
    max-width: 100%;
    height: auto;
    margin: 10px auto 14px auto;
    border: 1px solid #CBD5E1;
    border-radius: 10px;
    box-shadow: 0 6px 18px rgba(15, 23, 42, 0.08);
    break-inside: avoid;
    page-break-inside: avoid;
}
"""


def inline_images(html: str, base_dir: Path) -> str:
    """將 HTML 中的相對路徑圖片轉為 data URI，確保離線 PDF 渲染 100% 嵌入。"""

    def _replace(match: re.Match[str]) -> str:
        src = match.group(1)
        if src.startswith(("http://", "https://", "data:")):
            return match.group(0)
        img_path = (base_dir / src).resolve()
        if not img_path.is_file():
            print(f"[警告] 找不到圖片：{img_path}", file=sys.stderr)
            return match.group(0)
        b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
        mime = "image/png" if img_path.suffix.lower() == ".png" else "image/jpeg"
        return f'src="data:{mime};base64,{b64}"'

    return re.sub(r'src="([^"]+)"', _replace, html)


def find_browser() -> Path:
    for p in BROWSER_CANDIDATES:
        if p.is_file():
            return p
    raise FileNotFoundError("找不到 Microsoft Edge 或 Google Chrome，無法轉出 PDF。")


def build_pdf() -> int:
    if not MD_FILE.is_file():
        print(f"[錯誤] 找不到說明書：{MD_FILE}", file=sys.stderr)
        return 1

    md_text = MD_FILE.read_text(encoding="utf-8")
    body_html = markdown.markdown(
        md_text,
        extensions=["tables", "fenced_code", "sane_lists"],
    )
    body_html = inline_images(body_html, MD_FILE.parent)

    cover_img_path = DIST_DIR / "docs" / "images" / "01_overview.png"
    cover_img_html = ""
    if cover_img_path.is_file():
        b64 = base64.b64encode(cover_img_path.read_bytes()).decode("ascii")
        cover_img_html = f'<div class="cover-preview"><img src="data:image/png;base64,{b64}" alt="PulseHR 畫面預覽"></div>'

    full_html = f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<title>PulseHR 使用者說明書</title>
<style>{PRINT_CSS}</style>
</head>
<body>
  <section class="cover">
    <div>
      <div class="cover-brand">
        <div class="cover-logo">P</div>
        <div>
          <div class="cover-brand-text">PulseHR</div>
          <div class="cover-brand-sub">人資出勤分析平台 · 桌面版</div>
        </div>
      </div>

      <div class="cover-title-block">
        <div class="cover-pill">操作手冊 · 圖文完整版</div>
        <h1>PulseHR<br>使用者說明書</h1>
        <div class="cover-desc">
          專為人資與行政同事編寫的零門檻操作指南。免安裝 Python、免寫程式，
          完整收錄首次連線設定、統計報表、遲到查詢、漏打補登與員工調動等 7 大畫面實景截圖。
        </div>
      </div>

      {cover_img_html}
    </div>

    <div class="cover-footer">
      <div><strong>適用對象</strong>：人資 / 行政同仁</div>
      <div><strong>版本</strong>：v1.0（Windows 執行檔版）</div>
      <div><strong>更新日期</strong>：2026-12-13</div>
    </div>
  </section>

  <main class="content">
    {body_html}
  </main>
</body>
</html>
"""

    HTML_FILE.parent.mkdir(parents=True, exist_ok=True)
    HTML_FILE.write_text(full_html, encoding="utf-8")

    browser = find_browser()
    print(f"使用瀏覽器匯出 PDF：{browser}")
    cmd = [
        str(browser),
        "--headless",
        "--disable-gpu",
        "--no-pdf-header-footer",
        f"--print-to-pdf={PDF_FILE}",
        HTML_FILE.as_uri(),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if result.returncode != 0 or not PDF_FILE.is_file():
        print(f"[錯誤] 轉檔失敗：{result.stderr}", file=sys.stderr)
        return 2

    size_kb = PDF_FILE.stat().st_size / 1024
    print(f"PDF 產出成功：{PDF_FILE}（{size_kb:.1f} KB）")
    return 0


if __name__ == "__main__":
    raise SystemExit(build_pdf())
