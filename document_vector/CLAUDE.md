# Document Vector - ドキュメントベクトル検索システム

## 概要

各種ドキュメント（Excel, Word, PowerPoint, PDF）からテキストと画像を抽出し、ベクトル化してSQLiteに保存、自然言語で検索できるPoCシステム。

## 対応フォーマット

| 拡張子 | 形式 | ライブラリ |
|--------|------|------------|
| .xlsx | Excel | openpyxl |
| .docx | Word | python-docx |
| .pptx | PowerPoint | python-pptx |
| .pdf | PDF | PyMuPDF (fitz) |

## ディレクトリ構成

```
document_vector/
├── input/              # ドキュメントを配置（.xlsx/.docx/.pptx/.pdf）
├── temp/images/        # 抽出した画像
├── data/               # SQLiteデータベース (documents.db)
├── src/
│   ├── document_models.py # 共通データモデル
│   ├── document_parser.py # 統合パーサー（形式自動判別）
│   ├── excel_parser.py    # Excel解析
│   ├── word_parser.py     # Word解析
│   ├── pptx_parser.py     # PowerPoint解析
│   ├── pdf_parser.py      # PDF解析
│   ├── image_analyzer.py  # 画像解析（Claude/OpenAI）
│   ├── vectorizer.py      # ベクトル化（OpenAI Embeddings）
│   ├── database.py        # SQLite操作
│   └── search.py          # 検索CLI
├── main.py             # パイプライン実行
├── requirements.txt
├── .env                # APIキー設定
└── README.md
```

## 環境構築

```powershell
# 仮想環境作成
python -m venv venv
.\venv\Scripts\activate

# 依存関係インストール
pip install -r requirements.txt
```

## APIキー設定 (.env)

```
ANTHROPIC_API_KEY=your_key  # 省略可（OpenAIにフォールバック）
OPENAI_API_KEY=your_key     # 必須（Embeddings + 画像解析フォールバック）
```

## 使い方

### パイプライン実行

```powershell
# 通常実行（同じファイルは自動で上書き更新）
.\venv\Scripts\python.exe main.py

# DBを完全クリアして再実行
.\venv\Scripts\python.exe main.py --clear

# 画像解析をスキップ（テキストのみ）
.\venv\Scripts\python.exe main.py --no-images
```

### 検索

```powershell
# 単発クエリ
.\venv\Scripts\python.exe src/search.py -q "パスワード変更"

# 結果数指定
.\venv\Scripts\python.exe src/search.py -q "エラー対応" -n 10

# 対話モード
.\venv\Scripts\python.exe src/search.py
```

## 技術仕様

### 画像解析のフォールバック

`image_analyzer.py` は以下の優先順位でAPIを選択:

1. **ANTHROPIC_API_KEY が有効** → Claude (claude-sonnet-4-20250514)
2. **ANTHROPIC_API_KEY が無効/未設定** → OpenAI (gpt-4o-mini)

プレースホルダー値（`your_key`等）は無効として扱われる。

### 重複データの自動処理

- 同じファイルパス+ファイル名のドキュメントを再処理すると、既存レコードを自動削除してから新規追加
- inputフォルダからファイルを削除しても、DBのデータは残る（手動で`--clear`が必要）

### 共通データモデル

全パーサーは `ParsedDocument` 形式で統一:

```python
@dataclass
class ParsedDocument:
    file_path: str
    document_type: str   # "excel", "word", "powerpoint", "pdf"
    sections: list[ContentSection]

@dataclass
class ContentSection:
    name: str            # "Sheet1", "Slide 1", "Page 1", "Document" など
    text_content: str
    images: list[ImageData]
```

### 各形式の処理単位

| 形式 | セクション単位 | 備考 |
|------|---------------|------|
| Excel | シート | 各シートが1セクション |
| Word | ドキュメント全体 | 1ファイル=1セクション |
| PowerPoint | スライド | 各スライドが1セクション |
| PDF | ページ | 各ページが1セクション |

### データベース構造

SQLite (`data/documents.db`) に以下を保存:
- file_path: 元ドキュメントのパス
- sheet_name: セクション名（シート名/スライド番号/ページ番号等）
- content_type: "text" または "image_description"
- content: テキスト内容または画像説明
- image_path: 画像ファイルパス（画像の場合）
- embedding: ベクトル（1536次元、float64）

### ベクトル検索

- OpenAI `text-embedding-3-small` でベクトル化
- コサイン類似度で検索（numpy使用）
- ChromaDBはPython 3.14非対応のため不使用

## 注意事項

- Python 3.11以上推奨（3.14ではChromaDB使用不可）
- 画像解析はAPI料金が発生（Claude: 約0.01-0.05 USD/枚）
- 大量ファイル処理時は`--no-images`オプション推奨

### 形式別の制限事項

| 形式 | 制限事項 |
|------|----------|
| Excel | 数式は計算結果のみ取得（`data_only=True`）|
| Word | SmartArt、図形内テキストは抽出不可 |
| PowerPoint | SmartArt、グループ化図形は一部抽出不可 |
| PDF | スキャンPDF（画像PDF）はテキスト抽出不可（画像解析でOCR可能） |
