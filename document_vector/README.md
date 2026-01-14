# Excel手順書ベクトル検索システム

Excel手順書（.xlsx）からテキストと画像を抽出し、ベクトル化してDBに保存、自然言語で検索できるPoCシステム。

## 機能

- Excelファイルからテキストと埋め込み画像を抽出
- Claude API（claude-sonnet-4-20250514）で画像内容を解析・OCR
- OpenAI Embeddings（text-embedding-3-small）でテキストをベクトル化
- SQLiteでベクトルデータを保存
- コサイン類似度による自然言語検索

## 環境構築

### 1. 仮想環境の作成

```bash
python -m venv venv

# Windows
.\venv\Scripts\activate

# Linux/Mac
source venv/bin/activate
```

### 2. 依存関係のインストール

```bash
pip install -r requirements.txt
```

### 3. 環境変数の設定

`.env`ファイルを作成し、APIキーを設定：

```
ANTHROPIC_API_KEY=your_anthropic_api_key
OPENAI_API_KEY=your_openai_api_key
```

## 使い方

### 1. Excelファイルの配置

`./input/` フォルダにExcelファイル（.xlsx）を配置します。

### 2. パイプラインの実行

```bash
python main.py
```

オプション：
- `-i, --input`: 入力ディレクトリ（デフォルト: ./input）
- `-d, --database`: データベースパス（デフォルト: ./data/documents.db）
- `--no-images`: 画像解析をスキップ
- `--clear`: 処理前にデータベースをクリア
- `-v, --verbose`: 詳細ログ出力

### 3. 検索

```bash
# 対話モード
python src/search.py

# 単発クエリ
python src/search.py -q "パスワード変更手順"

# 結果数を指定
python src/search.py -q "エラー対応" -n 10
```

## ディレクトリ構成

```
document_vector/
├── input/              # 手順書Excelを配置
├── temp/images/        # 抽出した画像
├── data/               # SQLiteデータベース
├── src/
│   ├── excel_parser.py    # Excel解析
│   ├── image_analyzer.py  # 画像解析（Claude API）
│   ├── vectorizer.py      # ベクトル化（OpenAI）
│   ├── database.py        # DB操作
│   └── search.py          # 検索CLI
├── main.py             # パイプライン実行
├── requirements.txt
└── README.md
```

## API使用量の目安

- **Claude API**: 画像1枚あたり約0.01-0.05 USD
- **OpenAI Embeddings**: 1000トークンあたり約0.00002 USD

## 注意事項

- Python 3.11以上を推奨（3.14ではChromaDBが使用不可のためSQLite実装を使用）
- 大量の画像を処理する場合はAPI料金に注意
- `--no-images`オプションでテキストのみの処理も可能
