# Claude Codeへの指示（追加修正）

## 現状
document_vector/ プロジェクトは作成済み。
現在は画像解析にAnthropic Claude APIを使用する設計になっている。

## 修正要件
ANTHROPIC_API_KEYが環境変数に設定されていない場合、
OpenAI APIにフォールバックして動作するように修正する。

## 具体的な変更

### image_analyzer.py の修正
- 起動時に ANTHROPIC_API_KEY の有無をチェック
- ANTHROPIC_API_KEY がある場合：Claude（claude-sonnet-4-20250514）を使用
- ANTHROPIC_API_KEY がない場合：OpenAI（gpt-4o-mini）を使用
- どちらのAPIを使用しているかログ出力する

### 実装イメージ
```python
import os

def get_image_analyzer():
    if os.getenv("ANTHROPIC_API_KEY"):
        print("Using Anthropic Claude for image analysis")
        return AnthropicAnalyzer()
    elif os.getenv("OPENAI_API_KEY"):
        print("Using OpenAI GPT-4o-mini for image analysis")
        return OpenAIAnalyzer()
    else:
        raise ValueError("ANTHROPIC_API_KEY or OPENAI_API_KEY must be set")
```

### 両方のAnalyzerクラス
- 同じインターフェース（メソッド名・引数・戻り値）を持つこと
- analyze_image(image_path: str) -> str のような共通メソッド

## API仕様メモ

### OpenAI 画像解析の呼び出し方
```python
from openai import OpenAI

client = OpenAI()
response = client.chat.completions.create(
    model="gpt-4o-mini",
    messages=[
        {
            "role": "user",
            "content": [
                {"type": "text", "text": "この画像の内容を日本語で詳しく説明してください。テキストが含まれている場合は全て抽出してください。"},
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{base64_image}"}}
            ]
        }
    ]
)
```

## 確認事項
- 修正後、OPENAI_API_KEYのみ設定した状態で動作確認
- 既存のテスト用Excelで画像解析が正常に動くことを確認