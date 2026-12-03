# md2pdf

將包含**大量表格、Mermaid 圖表與各種程式碼**的 Markdown（特別適合 AI 產出的技術文件與評估報告）轉換為清爽、淺色技術文件風格的**直向 A4 PDF 報告**。

## 特色

- **自動目錄頁（TOC）**：自動擷取 YAML Front Matter 與標題層級，產生報告封面橫幅與可點擊跳轉的目錄頁，並附帶 PDF 書籤。
- **一致的直向 A4 排版與寬表格自適應**：超寬表格會自動分級緊湊化與等比縮放，絕不裁切；跨頁長表格每頁自動重複表頭且單列不被切斷；純數字欄位自動靠右對齊。
- **離線 Mermaid 圖表統一美學**：內建離線版 `mermaid.min.js`，套用與文件一致的淺色技術風配色；小圖保持自然尺寸不放大，大圖與長圖自動等比縮放不跨頁截斷。
- **多語言程式碼高亮**：使用 `Pygments` 支援主流程式語言高亮、右上角語言標示，以及長行自動換行防裁切。
- **完整 GFM 支援**：透過 `markdown-it-py` + `mdit-py-plugins` 原生支援表格、任務清單、註腳與 GitHub 風格提示框（`[!NOTE]`、`[!TIP]`、`[!IMPORTANT]`、`[!WARNING]`、`[!CAUTION]`）。

## 安裝

### 方式一：使用 `uv` 全域安裝（推薦）

安裝後可在**任意資料夾**直接執行 `md2pdf`，且因使用 `--editable`，修改本專案程式碼會即時生效：

```powershell
uv tool install --editable .
uv run playwright install chromium
```

### 方式二：使用 `pip` 安裝（備用方案，不依賴 `uv`）

本專案採用標準 `pyproject.toml`（PEP 621），若 `uv` 無法使用，直接用原生 `pip` 即可安裝：

```powershell
# 建議先建立虛擬環境（或直接安裝到目前 Python 環境）
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 以可編輯模式安裝，並下載 Chromium
pip install -e .
playwright install chromium
```

> 若想在「任何終端機」直接打 `md2pdf` 而不先啟動虛擬環境，也可以直接執行 `pip install --user -e .`（並確認 Python 的 `Scripts` 目錄在 `PATH` 中）。

## 使用方式

```powershell
# 基本單檔轉換（預設：直向 A4、清爽淺色技術風、自動目錄頁 + PDF 側邊欄書籤）
md2pdf report.md

# 指定輸出路徑
md2pdf report.md -o out/report.pdf

# 批次轉換整個資料夾（自動重用同一個瀏覽器實體加速）
md2pdf docs/ -o pdf_out/

# 切換為緊湊排版主題
md2pdf report.md --theme compact

# 關閉自動目錄頁
md2pdf report.md --no-toc

# 嚴格模式：若有任何 Mermaid 語法錯誤即中止
md2pdf report.md --strict

# 輸出中間 HTML 以便微調或除錯
md2pdf report.md --debug-html
```

## 測試

```powershell
uv run pytest -v
```
