# CLAUDE.md - SharePoint Downloader

## 概要

PostgreSQLから未ベクトル化ドキュメントを取得し、SharePointからダウンロード、ベクトル化してDBに保存するPythonツール。

## アーキテクチャ

```
PostgreSQL (sp_documents)
    │ vector_status='pending'
    ▼
┌─────────────────────┐
│ db_client.py        │  未処理ファイル一覧取得
└─────────────────────┘
    │
    ▼
┌─────────────────────┐
│ sp_client.py        │  PowerShell経由でダウンロード
│ Download-SPFile.ps1 │  DPAPI認証使用
└─────────────────────┘
    │
    ▼
┌─────────────────────┐
│ vectorize_processor │  document_vectorでパース
│ .py                 │  OpenAI Embeddingsでベクトル化
└─────────────────────┘
    │
    ▼
PostgreSQL (sp_documents)
    embedding, vector_status='completed'
```

## ファイル構成

```
sharepoint_downloader/
├── main.py                   # ダウンロードのみCLI
├── run_pipeline.py           # 統合パイプライン（推奨）
├── Download-SPFile.ps1       # PowerShellダウンローダー
├── requirements.txt
├── CLAUDE.md
├── README.md
├── temp/                     # 一時ファイル
│   └── images/               # 抽出画像
├── venv/                     # Python仮想環境
└── src/
    ├── __init__.py
    ├── config.py             # 設定（.envから読み込み）
    ├── db_client.py          # PostgreSQL操作
    ├── sp_client.py          # SharePointダウンロード
    ├── downloader.py         # ダウンロードオーケストレーション
    └── vectorize_processor.py # ベクトル化処理
```

## 環境変数（.env）

```env
# PostgreSQL
DB_HOST=10.20.249.224
DB_PORT=5432
DB_NAME=sharepointdb
DB_USER=sharepoint
DB_PASSWORD=xxx

# SharePoint
SP_SITE_URL=https://atg1935.sharepoint.com/sites/30g_00002/
SP_USER=SharePointTestUser05@atg1935.onmicrosoft.com
SP_PASSWORD=xxx  # Python直接認証用（通常は使用しない）

# OpenAI
OPENAI_API_KEY=sk-xxx
```

## 使用方法

### 仮想環境セットアップ

```powershell
python -m venv venv
.\venv\Scripts\pip.exe install -r requirements.txt
```

### 統合パイプライン実行

```powershell
# 10件処理（デフォルト）
.\venv\Scripts\python.exe run_pipeline.py

# 100件処理
.\venv\Scripts\python.exe run_pipeline.py --limit 100

# 統計表示
.\venv\Scripts\python.exe run_pipeline.py --stats

# processingをpendingにリセット
.\venv\Scripts\python.exe run_pipeline.py --reset

# ダウンロードのみ（ベクトル化スキップ）
.\venv\Scripts\python.exe run_pipeline.py --dry-run

# 一時ファイル保持
.\venv\Scripts\python.exe run_pipeline.py --keep-files
```

## 認証方式

### PowerShell経由（推奨）
- `Download-SPFile.ps1`を使用
- DPAPI暗号化パスワードファイル（`sharepoint_crawler/pass_*.txt`）
- Microsoft 365のレガシー認証ブロックを回避

### Python直接（非推奨）
- Office365-REST-Python-Client
- ユーザー名/パスワード認証
- レガシー認証がブロックされている場合は動作しない

## ベクトル化の仕様

### 対象形式
- xlsx, docx, pptx, pdf

### 処理フロー
1. document_vectorのパーサーでテキスト抽出
2. 全セクションのテキストを結合
3. 6000文字で切り詰め（日本語トークン対策）
4. OpenAI text-embedding-3-small でベクトル化（1536次元）
5. BYTEA形式でPostgreSQLに保存

### ステータス遷移
```
pending → processing → completed
                   ↘ error
```

## トラブルシューティング

### SharePoint接続エラー
```
SharePoint connection failed: An error occurred while retrieving auth cookies
```
→ PowerShell経由のダウンロードを使用（現在の実装）

### トークン数超過エラー
```
This model's maximum context length is 8192 tokens
```
→ MAX_CHARS_PER_CHUNKを減らす（現在6000文字）

### processingが残る
```powershell
.\venv\Scripts\python.exe run_pipeline.py --reset
```

## 依存関係

- Office365-REST-Python-Client（未使用だが互換性のため残存）
- psycopg2-binary
- openai
- numpy
- openpyxl, python-docx, python-pptx, PyMuPDF（document_vector経由）
- python-dotenv

## 注意事項

- パスワードファイル（pass_*.txt）はマシン固有
- 大量処理時はOpenAI APIコストに注意
- tempフォルダは処理後自動削除（--keep-filesで保持可能）
