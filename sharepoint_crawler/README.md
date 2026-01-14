# SharePoint File List Extractor

SharePoint Online のドキュメントライブラリからファイル一覧を再帰的に取得し、JSON形式で出力するツール。
取得したデータはPostgreSQLに格納し、将来的なベクトル化に対応。

## 目的
- SharePointのファイル一覧をベクトルDB化するための前処理
- ファイルメタデータ（名前、パス、サイズ、作成者、日時等）の抽出
- PostgreSQLへのデータ格納（pgvector対応スキーマ）

## 必要環境

### SharePoint Client Components SDK
- ダウンロード: https://www.microsoft.com/en-us/download/details.aspx?id=42038
- x64版: `sharepointclientcomponents_16-6906-1200_x64-en-us.msi`

### PostgreSQL（DB連携時のみ）
- PostgreSQL 16.6 バイナリが `lib\pgsql\pgsql\bin\` に配置済み
- pgvector拡張（オプション、スーパーユーザー権限要）

### パスワードファイルの作成
```powershell
$cred = Get-Credential -UserName "user@domain.onmicrosoft.com" -Message "パスワード入力"
$cred.Password | ConvertFrom-SecureString | Set-Content ".\pass_username.txt"
```
※ パスワードファイルは作成したマシン/ユーザーでのみ使用可能

## 使用方法

### ファイル一覧取得
```powershell
# 自動生成ファイル名（タイムスタンプ + ライブラリ名）
.\Get-SPFileList.ps1 `
    -SiteUrl "https://tenant.sharepoint.com/sites/sitename/" `
    -LibraryName "ドキュメント" `
    -OutputPath ".\Output" `
    -PasswordFile ".\pass_username.txt" `
    -UserName "user@domain.onmicrosoft.com"

# ファイル名を指定する場合
.\Get-SPFileList.ps1 `
    -SiteUrl "https://tenant.sharepoint.com/sites/sitename/" `
    -LibraryName "ドキュメント" `
    -OutputFile ".\Output\myfile.json" `
    -PasswordFile ".\pass_username.txt" `
    -UserName "user@domain.onmicrosoft.com"
```

### ライブラリ一覧確認
```powershell
# List-Libraries.ps1 内のURL/ユーザー/パスワードファイルを編集後
.\List-Libraries.ps1
```

## パラメータ

| パラメータ | 必須 | 説明 |
|-----------|------|------|
| `-SiteUrl` | Yes | SharePointサイトURL |
| `-LibraryName` | Yes | ドキュメントライブラリ名 |
| `-OutputPath` | No | 出力先ディレクトリ（デフォルト: `.\Output`） |
| `-OutputFile` | No | 出力ファイル名を直接指定（指定時は-OutputPathは無視） |
| `-PasswordFile` | No | パスワードファイルパス |
| `-UserName` | No | SharePointユーザー名 |
| `-IncludeVersions` | No | バージョン履歴を含める |
| `-BatchSize` | No | バッチサイズ（デフォルト: 5000） |

## 出力形式

```json
{
  "metadata": {
    "extractionDate": "2026-01-13T12:52:34Z",
    "siteUrl": "https://...",
    "libraryName": "ドキュメント",
    "totalItems": 50065,
    "totalFiles": 46805,
    "totalFolders": 3260,
    "totalSizeBytes": 17027891200,
    "totalSizeHuman": "16,240.26 MB"
  },
  "items": [
    {
      "Id": 123,
      "UniqueId": "xxx-xxx-xxx",
      "FileLeafRef": "sample.xlsx",
      "FileRef": "/sites/xxx/Documents/sample.xlsx",
      "FileDirRef": "/sites/xxx/Documents",
      "File_x0020_Size": 102400,
      "Created": "2025-01-01T09:00:00Z",
      "Modified": "2025-12-01T15:30:00Z",
      "Author": { "LookupValue": "山田 太郎", "Email": "..." },
      "Editor": { "LookupValue": "鈴木 花子", "Email": "..." }
    }
  ],
  "folderStructure": { ... }
}
```

## PostgreSQL連携

### DB接続設定
`db_config.json` を作成（Git管理外）：
```json
{
    "host": "10.20.249.224",
    "port": 5432,
    "database": "sharepointdb",
    "username": "sharepoint",
    "password": "your_password"
}
```

### DB初期化
```powershell
.\db\init_db.ps1
```

### データインポート

#### 単一ファイル（更新検知あり）
```powershell
.\Import-SPDataToDB.ps1 -JsonFile ".\Output\xxx_FileList.json"
```

#### 一括インポート（高速バッチ処理・UPSERT対応）
```powershell
# 単一ファイル
.\Import-SPDataToDB-Batch.ps1 -JsonFile ".\Output\xxx_FileList.json"

# ディレクトリ内の全JSONファイル
.\Import-SPDataToDB-Batch.ps1 -InputDir ".\Output"

# バッチサイズ指定（デフォルト: 100）
.\Import-SPDataToDB-Batch.ps1 -InputDir ".\Output" -BatchSize 200
```

**UPSERTモードの動作:**
- 新規レコード: INSERT
- 既存レコード（unique_idが一致）:
  - `sp_modified`が同じ: スキップ（何も変更しない）
  - `sp_modified`が異なる: UPDATE + `needs_reindex=TRUE`, `vector_status='pending'`
- **ベクトルデータ（embedding）は常に保持**されます

### DBスキーマ
- `sp_sites` - サイト管理
- `sp_libraries` - ライブラリ管理
- `sp_documents` - ドキュメント本体（ベクトル格納用カラム含む）
- `sp_crawl_logs` - クロール履歴

### パフォーマンス
- バッチインポート: 約12,000件/分
- 例: 12,833件 → 約56秒

## 実績

| サイト | ライブラリ | ファイル数 | サイズ |
|--------|-----------|-----------|--------|
| lf/document | D-02.LAFIT帳票 | 12,721 | 13.8GB |
| 30g_00002 | ドキュメント | 46,805 | 16.2GB |

## ファイル構成

```
D:\My Programs\sharepoint\
├── Get-SPFileList.ps1          # ファイル一覧取得スクリプト
├── List-Libraries.ps1          # ライブラリ一覧確認
├── Import-SPDataToDB.ps1       # DBインポート（更新検知あり）
├── Import-SPDataToDB-Batch.ps1 # DBインポート（高速バッチ）
├── check_db.ps1                # DB確認用
├── db_config.json              # DB接続設定（Git管理外）
├── db/
│   ├── schema.sql              # DBスキーマ定義
│   ├── init_db.ps1             # DB初期化スクリプト
│   └── reset_db.ps1            # DBリセット（テーブル削除）
├── lib/
│   └── pgsql/pgsql/bin/        # PostgreSQLクライアント
├── pass_O365.txt               # SharePointAdmin用パスワード
├── pass_TestUser05.txt         # TestUser05用パスワード
├── Output/                     # JSON出力先
├── refalence/                  # 既存スクリプト（参照用）
├── CLAUDE.md                   # AI Assistant用指示
└── README.md                   # このファイル
```

## 注意事項
- **読み取り専用**: SharePointへの書き込み・削除は行いません
- **認証**: レガシー認証（ユーザー名/パスワード）を使用
- **文字化け**: PowerShellスクリプトは英語で記述（日本語は文字化けする場合あり）
