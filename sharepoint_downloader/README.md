# SharePoint Downloader

PostgreSQLのsp_documentsテーブルからベクトル化が必要なドキュメントを特定し、SharePointからダウンロードしてベクトル化するツール。

## 処理フロー

```
sharepoint_crawl.ps1 (クロール)
        ↓
    PostgreSQL (sp_documents: vector_status='pending')
        ↓
sharepoint_downloader (このツール)
        ↓
    1. DBから未処理ファイル取得
    2. SharePointからダウンロード（PowerShell経由）
    3. document_vectorでテキスト抽出
    4. OpenAI Embeddingsでベクトル化
    5. PostgreSQLにベクトル保存
```

## セットアップ

### 1. 仮想環境作成

```powershell
cd sharepoint_downloader
python -m venv venv
.\venv\Scripts\pip.exe install -r requirements.txt
```

### 2. 環境変数設定

プロジェクトルートの `.env` を編集:

```env
# PostgreSQL
DB_HOST=10.20.249.224
DB_PORT=5432
DB_NAME=sharepointdb
DB_USER=sharepoint
DB_PASSWORD=your_password

# SharePoint
SP_SITE_URL=https://atg1935.sharepoint.com/sites/30g_00002/
SP_USER=SharePointTestUser05@atg1935.onmicrosoft.com
SP_PASSWORD=your_password  # 通常は不要（PowerShell経由のため）

# OpenAI (for embeddings)
OPENAI_API_KEY=sk-xxx
```

### 3. 認証ファイル確認

SharePointダウンロードには `sharepoint_crawler/pass_TestUser05.txt` が必要:

```powershell
# 存在確認
Test-Path ..\sharepoint_crawler\pass_TestUser05.txt
```

## 使い方

### 統合パイプライン（推奨）

```powershell
# 10件処理（デフォルト）
.\venv\Scripts\python.exe run_pipeline.py

# 50件処理
.\venv\Scripts\python.exe run_pipeline.py --limit 50

# 100件処理
.\venv\Scripts\python.exe run_pipeline.py --limit 100
```

### オプション

| オプション | 説明 |
|-----------|------|
| `--limit N` | 処理件数（デフォルト: 10） |
| `--stats` | 統計情報のみ表示 |
| `--reset` | processingステータスをpendingにリセット |
| `--dry-run` | ダウンロードのみ（ベクトル化スキップ） |
| `--keep-files` | 一時ファイルを削除しない |
| `--site URL` | 特定サイトのみ処理 |

### 使用例

```powershell
# 統計確認
.\venv\Scripts\python.exe run_pipeline.py --stats

# 出力例:
# === Vectorization Statistics ===
#   completed: 6 (0.0%)
#   pending: 49,930 (100.0%)
#   Total: 49,936
#   Pending (target extensions): 45,224

# エラー復旧
.\venv\Scripts\python.exe run_pipeline.py --reset
```

## ファイル構成

```
sharepoint_downloader/
├── main.py                     # ダウンロードのみのCLI
├── run_pipeline.py             # 統合パイプライン（推奨）
├── Download-SPFile.ps1         # PowerShellダウンローダー
├── requirements.txt
├── CLAUDE.md
├── README.md
├── temp/                       # ダウンロード一時保存先
└── src/
    ├── __init__.py
    ├── config.py               # 設定読み込み
    ├── db_client.py            # PostgreSQL操作
    ├── sp_client.py            # SharePoint操作（PowerShell経由）
    ├── downloader.py           # ダウンロードロジック
    └── vectorize_processor.py  # ベクトル化処理
```

## 処理対象ファイル

以下の拡張子のみ処理:
- `.xlsx` (Excel)
- `.docx` (Word)
- `.pptx` (PowerPoint)
- `.pdf` (PDF)

## ベクトル化の仕組み

1. `document_vector`のパーサーを使用してテキスト抽出
2. 全セクションのテキストを結合
3. 6000文字で切り詰め（日本語はトークン消費が多いため）
4. OpenAI `text-embedding-3-small` でベクトル化（1536次元）
5. PostgreSQLの`embedding`カラム（BYTEA）に保存

## ステータス遷移

```
pending → processing → completed
                   ↘ error
```

| ステータス | 説明 |
|-----------|------|
| pending | クロール済み、未ベクトル化 |
| processing | ダウンロード完了、ベクトル化中 |
| completed | ベクトル化完了 |
| error | エラー発生 |

## 注意事項

### 認証
- SharePointへのダウンロードはPowerShell経由（DPAPI認証）
- パスワードファイル（pass_*.txt）はマシン固有、別マシンでは使用不可

### APIコスト
- OpenAI Embeddings: 約$0.02 / 1M tokens
- 大量処理時はコストに注意

### ネットワーク
- SharePointダウンロードはファイルサイズに依存
- 大きなファイル（100MB超）は時間がかかる

## トラブルシューティング

### processingが残っている
```powershell
.\venv\Scripts\python.exe run_pipeline.py --reset
```

### SharePointダウンロードエラー
- `sharepoint_crawler/pass_TestUser05.txt` の存在確認
- SharePoint Client Components SDKのインストール確認

### トークン数超過エラー
- `vectorize_processor.py`の`MAX_CHARS_PER_CHUNK`を減らす（現在6000）

## 依存パッケージ

```
Office365-REST-Python-Client>=2.5.0
psycopg2-binary>=2.9.0
openai>=1.0.0
numpy>=2.0.0
openpyxl>=3.1.0
python-docx>=1.1.0
python-pptx>=0.6.23
PyMuPDF>=1.24.0
Pillow>=10.0.0
python-dotenv>=1.0.0
```
