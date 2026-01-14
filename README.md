# SharePoint Vector

SharePoint Onlineのドキュメントをベクトル化し、RAG検索を実現するシステム。

## 機能概要

1. **クロール**: SharePointからファイルメタデータを取得しPostgreSQLに格納
2. **ダウンロード**: 未ベクトル化ファイルをSharePointからダウンロード
3. **ベクトル化**: ドキュメントを解析し、OpenAI Embeddingsでベクトル化
4. **ダッシュボード**: ベクトル化状況をWebで可視化

## システム構成

```
SharePoint Online
       │
       ▼
┌──────────────────┐
│ sharepoint_      │  PowerShell
│ crawler          │  ファイル一覧取得 → PostgreSQL
└──────────────────┘
       │
       ▼
┌──────────────────┐
│ sharepoint_      │  Python
│ downloader       │  ダウンロード → ベクトル化 → PostgreSQL
└──────────────────┘
       │
       ▼
┌──────────────────┐
│ PHP Dashboard    │  PHP + IIS
│                  │  ベクトル化状況表示
└──────────────────┘
```

## クイックスタート

### 1. 環境設定

`.env`ファイルを編集:

```env
# OpenAI API Key
OPENAI_API_KEY=sk-xxx

# PostgreSQL
DB_HOST=10.20.249.224
DB_PORT=5432
DB_NAME=sharepointdb
DB_USER=sharepoint
DB_PASSWORD=xxx

# SharePoint
SP_SITE_URL=https://atg1935.sharepoint.com/sites/30g_00002/
SP_USER=SharePointTestUser05@atg1935.onmicrosoft.com
SP_PASSWORD=xxx
```

### 2. クロール実行（初回・更新時）

```powershell
cd sharepoint_crawler
.\sharepoint_crawl.ps1
```

### 3. ベクトル化実行

```powershell
cd sharepoint_downloader

# 仮想環境の作成（初回のみ）
python -m venv venv
.\venv\Scripts\pip.exe install -r requirements.txt

# ベクトル化実行
.\venv\Scripts\python.exe run_pipeline.py --limit 100
```

### 4. 統計確認

```powershell
.\venv\Scripts\python.exe run_pipeline.py --stats
```

出力例:
```
=== Vectorization Statistics ===
  completed: 6 (0.0%)
  pending: 49,930 (100.0%)
  Total: 49,936

  Pending (target extensions): 45,224
```

## コンポーネント詳細

### sharepoint_crawler（PowerShell）

SharePointからファイルメタデータを取得し、PostgreSQLに格納。

```powershell
# ファイル一覧取得
.\Get-SPFileList.ps1 -SiteUrl "https://xxx.sharepoint.com/sites/xxx/" `
    -LibraryName "ドキュメント" -OutputFile ".\Output\xxx.json"

# DBインポート
.\Import-SPDataToDB-Batch.ps1 -JsonFile ".\Output\xxx.json"
```

### sharepoint_downloader（Python）

DBから未ベクトル化ファイルを取得し、ダウンロード→ベクトル化→DB更新。

```powershell
# 統合パイプライン
python run_pipeline.py --limit 100

# オプション
--stats       # 統計表示のみ
--dry-run     # ダウンロードのみ（ベクトル化スキップ）
--reset       # processingステータスをpendingにリセット
--keep-files  # 一時ファイルを保持
```

### document_vector（Python）

ドキュメント解析ライブラリ。対応形式:

| 形式 | ライブラリ |
|------|-----------|
| .xlsx | openpyxl |
| .docx | python-docx |
| .pptx | python-pptx |
| .pdf | PyMuPDF |

### PHPダッシュボード

ベクトル化状況を可視化するWebアプリケーション。

- 統計サマリー（総数、完了、待機中、エラー）
- 進捗バー
- ファイルタイプ別統計
- 最新ベクトル化文書一覧（50件）
- フィルタ・検索機能

## データベース

### 接続情報

| 項目 | 値 |
|------|-----|
| Host | 10.20.249.224 |
| Port | 5432 |
| Database | sharepointdb |
| User | sharepoint |

### 主要テーブル

- `sp_sites` - サイト情報
- `sp_libraries` - ライブラリ情報
- `sp_documents` - ドキュメント情報 + ベクトル
- `sp_crawl_logs` - クロール履歴

### ベクトル化ステータス

| ステータス | 説明 |
|-----------|------|
| pending | ベクトル化待ち |
| processing | 処理中 |
| completed | 完了 |
| error | エラー |

## ディレクトリ構成

```
sharepoint_vector/
├── .env                      # 環境変数
├── CLAUDE.md                 # AI向け説明
├── README.md                 # このファイル
├── docs/
│   ├── dashboard_requirements.md
│   └── debug_connection.php
├── sharepoint_crawler/       # クロール（PowerShell）
├── sharepoint_downloader/    # ダウンロード＋ベクトル化（Python）
├── document_vector/          # ドキュメント解析ライブラリ
└── refalence/                # 参考資料
```

## 注意事項

### 認証方式
- SharePointへのアクセスはDPAPI暗号化パスワードファイルを使用
- パスワードファイル（pass_*.txt）はマシン固有で、別マシンでは使用不可
- レガシー認証（ユーザー名/パスワード）はMicrosoft 365でブロックされている場合あり

### APIコスト
- OpenAI Embeddings: 約$0.02 / 1M tokens
- 50,000件のベクトル化: 推定$2〜10
- 画像解析（Claude/GPT-4）: 約$0.01〜0.05 / 枚

### パフォーマンス
- クロール: 約12,000件/分（バッチインポート）
- ベクトル化: ファイルサイズ・ネットワーク依存

## トラブルシューティング

### ベクトル化エラーの復旧
```powershell
# processingステータスをリセット
.\venv\Scripts\python.exe run_pipeline.py --reset
```

### PHPダッシュボードが動作しない
1. `pdo_pgsql`拡張の確認
2. `php.ini`で`extension=pdo_pgsql`を有効化
3. IIS再起動

### SharePointダウンロードエラー
- pass_*.txtファイルの存在確認
- SharePoint Client Components SDKのインストール確認

## ライセンス

社内利用

## 作成日

2026-01-14
