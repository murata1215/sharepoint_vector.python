# SharePoint ファイル一覧取得ツール
## 仕様書

---

# 1. 概要

## 目的
SharePoint Online のファイル一覧を取得し、
**ベクトルDB化**するための前処理ツール

## 特徴
- ✅ 読み取り専用（SharePointを変更しない）
- ✅ 再帰的に全フォルダを探索
- ✅ JSON形式で出力
- ✅ 既存の認証基盤を流用

---

# 2. システム構成

```
┌─────────────────┐      ┌─────────────────────┐
│  PowerShell     │      │  SharePoint Online  │
│  スクリプト     │ ───▶ │  (Microsoft 365)    │
│                 │ CSOM │                     │
└─────────────────┘      └─────────────────────┘
        │
        ▼
┌─────────────────┐
│  JSON ファイル  │ ───▶  ベクトルDB
└─────────────────┘
```

---

# 3. 処理フロー

```
1. SharePoint に接続（ユーザー認証）
        ↓
2. 指定ライブラリを取得
        ↓
3. 全ファイル/フォルダを再帰取得
   （5,000件ずつページング）
        ↓
4. メタデータを抽出
        ↓
5. JSON ファイル出力
```

---

# 4. 取得できる情報

| 項目 | 説明 |
|------|------|
| ファイル名 | FileLeafRef |
| フルパス | FileRef |
| フォルダパス | FileDirRef |
| サイズ | File_x0020_Size |
| 作成日時 | Created |
| 更新日時 | Modified |
| 作成者 | Author（名前・メール） |
| 更新者 | Editor（名前・メール） |
| 一意ID | UniqueId, GUID |

---

# 5. 実行方法

## コマンド例
```powershell
.\Get-SPFileList.ps1 `
  -SiteUrl "https://xxx.sharepoint.com/sites/xxx/" `
  -LibraryName "ドキュメント" `
  -OutputPath ".\Output" `
  -PasswordFile ".\pass_user.txt" `
  -UserName "user@domain.com"
```

---

# 6. 出力形式（JSON）

```json
{
  "metadata": {
    "extractionDate": "2026-01-13T12:52:34Z",
    "totalFiles": 46805,
    "totalFolders": 3260,
    "totalSizeHuman": "16,240.26 MB"
  },
  "items": [
    {
      "FileLeafRef": "報告書.xlsx",
      "FileRef": "/sites/xxx/Documents/報告書.xlsx",
      "File_x0020_Size": 102400,
      "Author": { "LookupValue": "山田 太郎" },
      ...
    }
  ]
}
```

---

# 7. 実績データ

| サイト | ライブラリ | ファイル数 | サイズ | 処理時間 |
|--------|-----------|-----------|--------|----------|
| lf/document | D-02.LAFIT帳票 | 12,721件 | 13.8GB | 約30秒 |
| 30g_00002 | ドキュメント | 46,805件 | 16.2GB | 約3分 |

**合計: 約60,000ファイルの情報を取得済み**

---

# 8. 必要環境

## ソフトウェア
- Windows 10/11
- PowerShell 5.1以上
- SharePoint Client Components SDK (x64)

## 認証
- SharePoint へのアクセス権限を持つアカウント
- 暗号化パスワードファイル（マシン固有）

---

# 9. セキュリティ

## 安全性
- ✅ **読み取り専用** - ファイルの変更・削除なし
- ✅ **パスワード暗号化** - Windows DPAPI使用
- ✅ **TLS 1.2** - 通信は暗号化

## 注意点
- ⚠️ パスワードファイルは作成したPCでのみ有効
- ⚠️ パスワードファイルはGit管理しない

---

# 10. 今後の展開

## ベクトルDB化への流れ

```
JSON ファイル
    ↓
ファイル内容取得（別途実装）
    ↓
テキスト抽出
    ↓
Embedding生成
    ↓
ベクトルDB格納
```

---

# 11. ファイル構成

```
D:\My Programs\sharepoint\
├── Get-SPFileList.ps1    # メインスクリプト
├── List-Libraries.ps1    # ライブラリ一覧確認
├── pass_*.txt            # パスワードファイル
├── Output/               # JSON出力先
├── docs/                 # ドキュメント
├── CLAUDE.md             # AI指示ファイル
└── README.md             # プロジェクト説明
```

---

# 12. お問い合わせ

## 担当
- 開発: （担当者名）

## 関連資料
- README.md - 詳細な使用方法
- CLAUDE.md - AI開発ルール
