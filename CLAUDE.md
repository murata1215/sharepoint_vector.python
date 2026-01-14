# CLAUDE.md - SharePoint Vector プロジェクト

## 重要ルール

### 作業完了時の必須タスク
1. **CLAUDE.md を更新する** - 新機能・変更点・新しいルールや注意点を反映
2. **README.md を更新する** - 使い方・セットアップ手順の変更を反映
3. 各サブコンポーネントに変更があった場合は、そのディレクトリのCLAUDE.md/README.mdも更新

### コーディング規約
- Pythonは型ヒントを使用
- PowerShellスクリプトは英語コメント（文字化け防止）
- エラーハンドリングを必ず実装
- 機密情報（パスワード、APIキー）は.envで管理

---

## プロジェクト概要

SharePoint Onlineからドキュメントをクロールし、ベクトル化してRAG（Retrieval-Augmented Generation）検索を実現するシステム。

## アーキテクチャ

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│ SharePoint      │     │ PostgreSQL      │     │ PHP Dashboard   │
│ Online          │────▶│ (sharepointdb)  │◀────│ (IIS)           │
└─────────────────┘     └─────────────────┘     └─────────────────┘
        │                       ▲
        │                       │
        ▼                       │
┌─────────────────┐     ┌─────────────────┐
│ sharepoint_     │────▶│ sharepoint_     │
│ crawler (PS)    │     │ downloader (Py) │
└─────────────────┘     └─────────────────┘
                               │
                               ▼
                        ┌─────────────────┐
                        │ document_vector │
                        │ (パーサー)       │
                        └─────────────────┘
```

## コンポーネント構成

| コンポーネント | 言語 | 役割 |
|--------------|------|------|
| sharepoint_crawler | PowerShell | SharePointクロール、メタデータ取得 |
| sharepoint_downloader | Python | ファイルダウンロード、ベクトル化 |
| document_vector | Python | ドキュメント解析ライブラリ |
| PHPダッシュボード | PHP | ベクトル化状況の可視化 |

## 環境情報

### データベース
- **DBMS**: PostgreSQL
- **Host**: 10.20.249.224:5432
- **Database**: sharepointdb
- **User**: sharepoint

### SharePoint
- **テナント**: atg1935.sharepoint.com
- **テストユーザー**: SharePointTestUser05@atg1935.onmicrosoft.com
- **認証**: DPAPI暗号化パスワードファイル（sharepoint_crawler/pass_*.txt）

### API
- **OpenAI**: text-embedding-3-small（ベクトル化）
- **Anthropic Claude**: 画像解析（オプション）

## ディレクトリ構成

```
sharepoint_vector/
├── .env                      # 環境変数（APIキー、DB接続情報）
├── CLAUDE.md                 # このファイル
├── README.md                 # プロジェクト説明
├── docs/                     # ドキュメント
│   └── dashboard_requirements.md  # ダッシュボード要件書
├── sharepoint_crawler/       # クロール処理（PowerShell）
│   ├── Get-SPFileList.ps1
│   ├── Import-SPDataToDB-Batch.ps1
│   ├── sharepoint_crawl.ps1
│   ├── db/schema.sql
│   └── pass_*.txt            # 認証ファイル
├── sharepoint_downloader/    # ダウンロード＋ベクトル化（Python）
│   ├── main.py               # ダウンロードCLI
│   ├── run_pipeline.py       # 統合パイプライン
│   ├── Download-SPFile.ps1   # PowerShellダウンローダー
│   └── src/
│       ├── config.py
│       ├── db_client.py
│       ├── sp_client.py
│       ├── downloader.py
│       └── vectorize_processor.py
└── document_vector/          # ドキュメント解析ライブラリ
    └── src/
        ├── document_parser.py
        ├── excel_parser.py
        ├── word_parser.py
        ├── pptx_parser.py
        ├── pdf_parser.py
        └── vectorizer.py
```

## 主要コマンド

### クロール実行
```powershell
cd sharepoint_crawler
.\sharepoint_crawl.ps1
```

### ベクトル化実行
```powershell
cd sharepoint_downloader
.\venv\Scripts\python.exe run_pipeline.py --limit 100
```

### 統計確認
```powershell
cd sharepoint_downloader
.\venv\Scripts\python.exe run_pipeline.py --stats
```

## DBスキーマ（主要テーブル）

### sp_documents
| カラム | 型 | 説明 |
|--------|-----|------|
| id | INTEGER | 主キー |
| file_name | VARCHAR | ファイル名 |
| file_path | VARCHAR | サーバー相対パス |
| file_type | VARCHAR | 拡張子 |
| file_size | BIGINT | サイズ（バイト） |
| vector_status | VARCHAR | pending/processing/completed/error |
| vector_updated_at | TIMESTAMP | ベクトル化日時 |
| embedding | BYTEA | ベクトルデータ（1536次元） |

### vector_status遷移
```
pending → processing → completed
                   ↘ error
```

## 注意事項

### 認証
- SharePoint認証はDPAPI暗号化パスワードファイルを使用
- パスワードファイルはマシン固有（別マシンでは復号不可）
- `.env`のSP_PASSWORDはPython用（レガシー認証が無効な場合は動作しない）

### APIコスト
- OpenAI Embeddings: 約$0.02 / 1M tokens
- 50,000件の見積もり: $2〜10

### ベクトル化対象
- 対象形式: xlsx, docx, pptx, pdf
- 日本語テキストはトークン消費が多いため、6000文字で切り詰め

## トラブルシューティング

### ベクトル化がエラーになる
```powershell
# processingステータスをリセット
.\venv\Scripts\python.exe run_pipeline.py --reset
```

### SharePoint認証エラー
- PowerShell経由のダウンロードを使用（sp_client.py）
- pass_*.txtファイルの存在確認

### PHPダッシュボードが表示されない
- pdo_pgsql拡張の有効化確認
- php.iniで `extension=pdo_pgsql` を有効化

## 関連ドキュメント

- [sharepoint_crawler/CLAUDE.md](sharepoint_crawler/CLAUDE.md)
- [sharepoint_downloader/README.md](sharepoint_downloader/README.md)
- [document_vector/CLAUDE.md](document_vector/CLAUDE.md)
- [docs/dashboard_requirements.md](docs/dashboard_requirements.md)
