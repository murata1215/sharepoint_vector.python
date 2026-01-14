# CLAUDE.md - AI Assistant Instructions

## Project Overview
SharePoint Online からファイル一覧を取得し、PostgreSQL に格納してベクトルDB化するためのツール群

## Important Rules

### 作業完了時の必須タスク
1. **README.md を更新する** - 新機能・変更点を反映
2. **CLAUDE.md を更新する** - 新しいルールや注意点があれば追記

### コーディング規約
- PowerShellスクリプトは英語コメントを使用（文字化け防止）
- 既存のrefalence配下のパターンを踏襲
- エラーハンドリングを必ず実装

### 認証情報
- パスワードファイルはWindows DPAPI暗号化（マシン/ユーザー固有）
- パスワードファイルはGitにコミットしない
- ユーザー別にパスワードファイルを作成: `pass_[UserName].txt`
- DB接続情報は `db_config.json` に格納（Gitにコミットしない）

### 環境依存
- SharePoint Client Components SDK (x64) が必要
- DLLパス: `C:\Program Files\Common Files\Microsoft Shared\Web Server Extensions\16\ISAPI\`
- PostgreSQLクライアント: `lib\pgsql\pgsql\bin\psql.exe`（自動ダウンロード済み）

## Key Files

### SharePoint関連
| ファイル | 説明 |
|---------|------|
| `Get-SPFileList.ps1` | メインスクリプト - ファイル一覧をJSON出力 |
| `List-Libraries.ps1` | ライブラリ一覧確認用 |
| `pass_O365.txt` | SharePointAdmin用パスワード |
| `pass_TestUser05.txt` | TestUser05用パスワード |
| `Output/` | JSON出力先 |
| `refalence/` | 既存のアップロードスクリプト（参照用） |

### PostgreSQL関連
| ファイル | 説明 |
|---------|------|
| `db/schema.sql` | DBスキーマ定義 |
| `db/init_db.ps1` | DB初期化スクリプト |
| `db/reset_db.ps1` | DBリセットスクリプト |
| `db_config.json` | DB接続設定（Git管理外） |
| `Import-SPDataToDB-Batch.ps1` | 高速バッチインポート（推奨） |
| `Import-SPDataToDB.ps1` | 単件インポート（低速・参考用） |
| `lib/pgsql/` | PostgreSQLクライアントツール |

## Database Schema

### テーブル構成
- `sp_sites` - サイト管理
- `sp_libraries` - ライブラリ管理
- `sp_documents` - ドキュメントメタデータ・ベクトル格納
- `sp_crawl_logs` - クロール履歴

### ベクトル化対応
- `vector_status`: pending / processing / completed / error
- `needs_reindex`: 再インデックス要否フラグ
- `embedding`: ベクトルデータ格納（現在BYTEA、pgvector有効化後にvector(1536)に変更可能）

## Usage Examples

```powershell
# ファイル一覧取得（自動生成ファイル名）
.\Get-SPFileList.ps1 -SiteUrl "https://xxx.sharepoint.com/sites/xxx/" -LibraryName "ドキュメント" -OutputPath ".\Output" -PasswordFile ".\pass_O365.txt" -UserName "user@domain.com"

# ファイル一覧取得（ファイル名を指定）
.\Get-SPFileList.ps1 -SiteUrl "https://xxx.sharepoint.com/sites/xxx/" -LibraryName "ドキュメント" -OutputFile ".\Output\myfile.json" -PasswordFile ".\pass_O365.txt" -UserName "user@domain.com"

# ライブラリ一覧確認
.\List-Libraries.ps1

# DB初期化（初回のみ）
.\db\init_db.ps1

# JSONファイルをDBにインポート
.\Import-SPDataToDB-Batch.ps1 -JsonFile ".\Output\xxx_FileList.json"

# Outputフォルダ内の全JSONをインポート
.\Import-SPDataToDB-Batch.ps1 -InputDir ".\Output"

# DBリセット（全テーブル削除）
.\db\reset_db.ps1
```

## Performance Notes
- バッチインポート: 約12,000件/1分（100件/バッチ）
- 単件インポート: 約500件/5分（非推奨）

## Notes
- SharePoint操作は読み取り専用（書き込みなし）
- 大量ファイル取得時はバッチサイズ5000でページング
- pgvector拡張はスーパーユーザー権限が必要

## UPSERT動作（Import-SPDataToDB-Batch.ps1）
- 再クロール時: Modified日時が同じならスキップ、異なればUPDATE + ベクトルリセット
- **ベクトルデータ（embedding）は常に保持される**
- 差分更新により、既存のベクトルデータを消さずに新規/変更ファイルのみ処理可能
- `ON CONFLICT (unique_id)` を使用するため、`unique_id`カラムにUNIQUE制約が必要

## 巡回済みサイト

### 30g_00002（30G_販売店システム本部）
| 項目 | 値 |
|------|-----|
| サイトURL | `https://atg1935.sharepoint.com/sites/30g_00002/` |
| ライブラリ名 | `ドキュメント`（※「Shared Documents」ではない） |
| ファイル数 | 46,807件 |
| フォルダ数 | 3,260件 |
| 総サイズ | 約16GB |
| 出力ファイル | `Output\30g_00002.json` |

**巡回コマンド:**
```powershell
.\Get-SPFileList.ps1 -SiteUrl "https://atg1935.sharepoint.com/sites/30g_00002/" -LibraryName "ドキュメント" -OutputFile ".\Output\30g_00002.json" -PasswordFile ".\pass_TestUser05.txt" -UserName "SharePointTestUser05@atg1935.onmicrosoft.com"
```

## テスト用アカウント

| ユーザー | パスワードファイル |
|---------|-------------------|
| SharePointTestUser05@atg1935.onmicrosoft.com | `pass_TestUser05.txt` |

## ベクトル化コスト見積もり（OpenAI Embedding API）

| モデル | 料金 | 50,000件の概算 |
|--------|------|----------------|
| text-embedding-3-small | $0.02 / 1M tokens | $2〜10 |
| text-embedding-ada-002 | $0.10 / 1M tokens | $10〜50 |
| text-embedding-3-large | $0.13 / 1M tokens | $13〜65 |

※ 1ファイルあたり平均 1,000〜5,000 トークンと仮定
※ APIコストより、ファイルダウンロード＋テキスト抽出の時間がボトルネック

### フィルタリング推奨条件
- ファイル形式: `.pdf`, `.docx`, `.xlsx`, `.pptx` のみ
- フォルダ: 特定のフォルダ配下のみ
- 更新日: 直近1年以内
- サイズ: 10KB〜10MB（空ファイルや巨大ファイルを除外）
