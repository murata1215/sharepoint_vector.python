# SharePoint ベクトル化ダッシュボード 要件書

## 1. 概要

### 1.1 目的
SharePointからクロールした文書のベクトル化状況を可視化し、進捗管理を行うWebダッシュボードを構築する。

### 1.2 システム構成
```
[ブラウザ] → [IIS + PHP] → [PostgreSQL]
                               ↑
                          sharepointdb
```

### 1.3 対象ユーザー
- システム管理者
- ベクトル化処理の運用担当者

---

## 2. 機能要件

### 2.1 ダッシュボード画面（トップページ）

#### 2.1.1 統計サマリー
| 項目 | 説明 |
|------|------|
| 総ドキュメント数 | sp_documents の全レコード数（フォルダ除く） |
| ベクトル化済み | vector_status = 'completed' の件数 |
| 処理中 | vector_status = 'processing' の件数 |
| 待機中 | vector_status = 'pending' の件数 |
| エラー | vector_status = 'error' の件数 |
| 進捗率 | completed / 総数 × 100 (%) |

#### 2.1.2 進捗バー
- 視覚的な進捗表示（プログレスバー）
- 色分け: completed(緑), processing(青), pending(グレー), error(赤)

#### 2.1.3 ファイルタイプ別統計
- 対象形式（xlsx, docx, pptx, pdf）の内訳表示
- 各形式のベクトル化状況

### 2.2 最新ベクトル化文書一覧

#### 2.2.1 表示項目
| カラム | DBフィールド | 説明 |
|--------|-------------|------|
| ID | id | ドキュメントID |
| ファイル名 | file_name | ファイル名（長い場合は省略表示） |
| パス | folder_path | フォルダパス |
| タイプ | file_type | 拡張子 |
| サイズ | file_size | ファイルサイズ（KB/MB表示） |
| 更新者 | editor_name | 最終更新者名 |
| SP更新日時 | sp_modified | SharePoint上の更新日時 |
| ベクトル化日時 | vector_updated_at | ベクトル化完了日時 |
| ステータス | vector_status | pending/processing/completed/error |

#### 2.2.2 機能
- デフォルト表示: 50件
- ソート: vector_updated_at DESC（最新順）
- ページネーション対応
- ステータスでのフィルタリング
- ファイルタイプでのフィルタリング

### 2.3 検索・フィルタ機能

| フィルタ項目 | 説明 |
|-------------|------|
| ステータス | pending / processing / completed / error |
| ファイルタイプ | xlsx / docx / pptx / pdf / その他 |
| ファイル名 | 部分一致検索 |
| 日付範囲 | vector_updated_at の範囲指定 |

---

## 3. 画面設計

### 3.1 レイアウト案

```
┌─────────────────────────────────────────────────────────────┐
│  SharePoint ベクトル化ダッシュボード                          │
├─────────────────────────────────────────────────────────────┤
│  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌────────┐ │
│  │ 総数    │ │ 完了    │ │ 処理中  │ │ 待機中  │ │ エラー │ │
│  │ 49,936  │ │    6    │ │    0    │ │ 49,930  │ │    0   │ │
│  └─────────┘ └─────────┘ └─────────┘ └─────────┘ └────────┘ │
├─────────────────────────────────────────────────────────────┤
│  進捗: [████░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░] 0.01%     │
├─────────────────────────────────────────────────────────────┤
│  ファイルタイプ別:                                           │
│  xlsx: 11,575件 (6完了)  docx: 29,316件  pptx: 373件  ...   │
├─────────────────────────────────────────────────────────────┤
│  フィルタ: [ステータス▼] [タイプ▼] [検索...] [🔍]            │
├─────────────────────────────────────────────────────────────┤
│  最新ベクトル化文書                                          │
│  ┌────┬──────────────────┬──────┬────────┬─────────┬──────┐ │
│  │ ID │ ファイル名        │ タイプ│ サイズ  │ 更新日時 │状態  │ │
│  ├────┼──────────────────┼──────┼────────┼─────────┼──────┤ │
│  │101 │ 報告書_2026.xlsx │ xlsx │ 35KB   │ 01/14   │ ✓    │ │
│  │102 │ 仕様書.docx      │ docx │ 1.2MB  │ 01/14   │ ✓    │ │
│  │... │ ...              │ ...  │ ...    │ ...     │ ...  │ │
│  └────┴──────────────────┴──────┴────────┴─────────┴──────┘ │
│  [<前へ] ページ 1/999 [次へ>]                                │
└─────────────────────────────────────────────────────────────┘
```

### 3.2 レスポンシブ対応
- PC（1200px以上）: 全カラム表示
- タブレット（768px〜1199px）: 一部カラム省略
- モバイル（767px以下）: カード形式表示

---

## 4. データベース仕様

### 4.1 接続情報

| 項目 | 値 |
|------|-----|
| DBMS | PostgreSQL |
| ホスト | 10.20.249.224 |
| ポート | 5432 |
| データベース名 | sharepointdb |
| ユーザー | sharepoint |
| パスワード | （別途提供） |

### 4.2 使用テーブル

#### sp_documents（メインテーブル）

| カラム名 | 型 | 説明 |
|---------|-----|------|
| id | INTEGER | 主キー（自動採番） |
| library_id | INTEGER | ライブラリID（外部キー） |
| sp_id | INTEGER | SharePoint内部ID |
| unique_id | UUID | SharePoint一意ID |
| file_name | VARCHAR(500) | ファイル名 |
| file_path | VARCHAR(1000) | サーバー相対パス |
| folder_path | VARCHAR(1000) | フォルダパス |
| file_type | VARCHAR(50) | 拡張子（xlsx, docx等） |
| file_size | BIGINT | ファイルサイズ（バイト） |
| is_folder | BOOLEAN | フォルダフラグ |
| sp_created | TIMESTAMP | SharePoint作成日時 |
| sp_modified | TIMESTAMP | SharePoint更新日時 |
| author_name | VARCHAR(255) | 作成者名 |
| author_email | VARCHAR(255) | 作成者メール |
| editor_name | VARCHAR(255) | 更新者名 |
| editor_email | VARCHAR(255) | 更新者メール |
| vector_status | VARCHAR(20) | ベクトル化ステータス |
| vector_updated_at | TIMESTAMP | ベクトル化日時 |
| embedding | BYTEA | ベクトルデータ（1536次元） |
| needs_reindex | BOOLEAN | 再インデックス要否 |
| created_at | TIMESTAMP | レコード作成日時 |
| updated_at | TIMESTAMP | レコード更新日時 |

#### vector_status の値

| 値 | 説明 |
|----|------|
| pending | ベクトル化待ち |
| processing | 処理中 |
| completed | 完了 |
| error | エラー |

#### sp_sites（サイト情報）

| カラム名 | 型 | 説明 |
|---------|-----|------|
| id | INTEGER | 主キー |
| site_url | VARCHAR(500) | SharePointサイトURL |
| site_name | VARCHAR(255) | サイト名 |

#### sp_libraries（ライブラリ情報）

| カラム名 | 型 | 説明 |
|---------|-----|------|
| id | INTEGER | 主キー |
| site_id | INTEGER | サイトID（外部キー） |
| library_id | UUID | ライブラリID |
| library_name | VARCHAR(255) | ライブラリ名 |

---

## 5. APIエンドポイント（推奨）

REST API形式での実装を推奨。

### 5.1 統計情報取得
```
GET /api/stats.php
```

**レスポンス例:**
```json
{
  "total": 49936,
  "completed": 6,
  "processing": 0,
  "pending": 49930,
  "error": 0,
  "progress_percent": 0.01,
  "by_type": {
    "xlsx": {"total": 11575, "completed": 6},
    "docx": {"total": 29316, "completed": 0},
    "pptx": {"total": 373, "completed": 0},
    "pdf": {"total": 3960, "completed": 0}
  },
  "updated_at": "2026-01-14T14:45:12Z"
}
```

### 5.2 ドキュメント一覧取得
```
GET /api/documents.php?status=completed&type=xlsx&page=1&limit=50&sort=vector_updated_at&order=desc
```

**パラメータ:**
| パラメータ | 型 | デフォルト | 説明 |
|-----------|-----|----------|------|
| status | string | all | フィルタ: pending/processing/completed/error/all |
| type | string | all | ファイルタイプフィルタ |
| search | string | - | ファイル名検索（部分一致） |
| page | int | 1 | ページ番号 |
| limit | int | 50 | 1ページあたりの件数 |
| sort | string | vector_updated_at | ソートカラム |
| order | string | desc | ソート順: asc/desc |

**レスポンス例:**
```json
{
  "data": [
    {
      "id": 44396,
      "file_name": "TOKAI報告メール受信記録new.xlsx",
      "folder_path": "/sites/30g_00002/Documents/運用",
      "file_type": "xlsx",
      "file_size": 36119,
      "file_size_human": "35.3 KB",
      "editor_name": "山田 太郎",
      "sp_modified": "2025-12-15T10:30:00Z",
      "vector_status": "completed",
      "vector_updated_at": "2026-01-14T14:45:12Z"
    }
  ],
  "pagination": {
    "current_page": 1,
    "total_pages": 1,
    "total_records": 6,
    "limit": 50
  }
}
```

---

## 6. 技術要件

### 6.1 サーバー環境
| 項目 | 要件 |
|------|------|
| Webサーバー | IIS 10.0以上 |
| PHP | 8.0以上 |
| PostgreSQL拡張 | pdo_pgsql または pgsql |

### 6.2 PHP拡張機能
```
- pdo_pgsql（推奨）または pgsql
- json
- mbstring
```

### 6.3 推奨ライブラリ（フロントエンド）
| ライブラリ | 用途 |
|-----------|------|
| Bootstrap 5 | UIフレームワーク |
| Chart.js | グラフ表示（オプション） |
| DataTables | テーブル表示・ページネーション |

### 6.4 セキュリティ要件
- DB接続情報は設定ファイルで管理（Webルート外に配置）
- SQLインジェクション対策（プリペアドステートメント使用）
- XSS対策（出力エスケープ）
- 必要に応じてBasic認証またはIP制限

---

## 7. SQLサンプル

### 7.1 統計情報取得
```sql
-- 全体統計
SELECT
    COUNT(*) FILTER (WHERE is_folder = FALSE) as total,
    COUNT(*) FILTER (WHERE vector_status = 'completed' AND is_folder = FALSE) as completed,
    COUNT(*) FILTER (WHERE vector_status = 'processing' AND is_folder = FALSE) as processing,
    COUNT(*) FILTER (WHERE vector_status = 'pending' AND is_folder = FALSE) as pending,
    COUNT(*) FILTER (WHERE vector_status = 'error' AND is_folder = FALSE) as error
FROM sp_documents;
```

### 7.2 ファイルタイプ別統計
```sql
SELECT
    file_type,
    vector_status,
    COUNT(*) as count
FROM sp_documents
WHERE is_folder = FALSE
  AND file_type IN ('xlsx', 'docx', 'pptx', 'pdf')
GROUP BY file_type, vector_status
ORDER BY file_type, vector_status;
```

### 7.3 ドキュメント一覧（ページネーション付き）
```sql
SELECT
    d.id,
    d.file_name,
    d.folder_path,
    d.file_type,
    d.file_size,
    d.editor_name,
    d.sp_modified,
    d.vector_status,
    d.vector_updated_at,
    s.site_url
FROM sp_documents d
LEFT JOIN sp_libraries l ON d.library_id = l.id
LEFT JOIN sp_sites s ON l.site_id = s.id
WHERE d.is_folder = FALSE
  AND d.vector_status = 'completed'  -- フィルタ条件
ORDER BY d.vector_updated_at DESC
LIMIT 50 OFFSET 0;  -- ページネーション
```

### 7.4 ファイル名検索
```sql
SELECT *
FROM sp_documents
WHERE is_folder = FALSE
  AND file_name ILIKE '%検索キーワード%'
ORDER BY vector_updated_at DESC
LIMIT 50;
```

---

## 8. ファイル構成案

```
/inetpub/wwwroot/sp_dashboard/
├── index.php                 # ダッシュボードメイン画面
├── api/
│   ├── stats.php            # 統計API
│   └── documents.php        # ドキュメント一覧API
├── config/
│   └── database.php         # DB接続設定（Webルート外推奨）
├── includes/
│   ├── db.php               # DB接続クラス
│   └── functions.php        # 共通関数
├── assets/
│   ├── css/
│   │   └── style.css        # カスタムスタイル
│   └── js/
│       └── dashboard.js     # ダッシュボードJS
└── vendor/                   # 外部ライブラリ（Bootstrap等）
```

---

## 9. 今後の拡張案（参考）

### 9.1 検索機能
- ベクトル類似検索（埋め込みを使った意味検索）
- 全文検索との組み合わせ

### 9.2 運用機能
- ベクトル化ジョブの手動実行ボタン
- エラードキュメントの再処理機能
- ベクトル化対象の絞り込み設定

### 9.3 分析機能
- 日別・週別のベクトル化推移グラフ
- ファイルサイズ分布
- 処理時間統計

---

## 10. 連絡先・補足

### 10.1 関連リポジトリ
- sharepoint_crawler: SharePointクロール処理（PowerShell）
- sharepoint_downloader: ダウンロード＋ベクトル化処理（Python）
- document_vector: ドキュメント解析・ベクトル化ライブラリ（Python）

### 10.2 補足事項
- ベクトルデータ（embedding）は1536次元のfloat64配列をバイナリ化して格納
- 日本語ファイル名はUTF-8で格納されている
- 大量データ（約5万件）があるため、インデックスを活用したクエリ最適化が必要

---

**作成日**: 2026-01-14
**作成者**: sharepoint_vector開発チーム
