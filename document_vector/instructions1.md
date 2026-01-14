# Claude Codeへの指示

## 目的
Excel手順書（.xlsx）からテキストと画像を抽出し、ベクトル化してDBに保存、
簡易検索できるPoCシステムを作成する。

## 環境
- Python 3.11+
- 仮想環境を作成して依存関係を管理

## 入力
- ./input/ フォルダに手順書Excel（.xlsx）を配置
- Excelには複数シート、セル内テキスト、埋め込み画像が含まれる

## 処理要件

### 1. Excel解析モジュール（excel_parser.py）
- openpyxlを使用
- 各シートからセルのテキストデータを抽出（座標情報も保持）
- 埋め込み画像を抽出して ./temp/images/ に保存
- 画像とシート/おおよその位置の対応関係を記録

### 2. 画像解析モジュール（image_analyzer.py）
- Anthropic Claude APIを使用（claude-sonnet-4-20250514）
- 抽出した画像の内容を日本語で説明させる
- スクリーンショットの場合はOCR的に画面内のテキストも抽出

### 3. ベクトル化モジュール（vectorizer.py）
- OpenAI text-embedding-3-small または sentence-transformers を使用
- ファイルごとに以下をベクトル化：
  - シート単位のテキスト内容
  - 画像の説明文
- チャンク分割の考慮（長すぎる場合）

### 4. DB保存（database.py）
- SQLite + sqlite-vss または ChromaDB（ローカル完結）
- 保存項目：
  - ファイルパス
  - シート名
  - 元テキスト
  - 画像説明（あれば）
  - ベクトル

### 5. 検索CLI（search.py）
- コマンドラインから自然言語で検索
- 上位N件のファイル名・シート名・該当テキストを表示

## 出力構成

document_vector/
├── input/              # 手順書Excelを配置
├── temp/images/        # 抽出した画像
├── data/               # SQLite or ChromaDB
├── src/
│   ├── excel_parser.py
│   ├── image_analyzer.py
│   ├── vectorizer.py
│   ├── database.py
│   └── search.py
├── main.py             # 全体のパイプライン実行
├── requirements.txt
└── README.md

## API キー
- ANTHROPIC_API_KEY: 環境変数から読み込み
- OPENAI_API_KEY: 環境変数から読み込み（OpenAI Embedding使う場合）

## まず最初にやること
1. 依存関係のインストール
2. ./input/ に配置された1つのExcelで動作確認
3. 各ステップの処理結果をログ出力して確認できるようにする

