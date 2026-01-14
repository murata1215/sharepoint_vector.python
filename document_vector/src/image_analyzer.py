"""
Image analyzer module with Anthropic Claude / OpenAI GPT-4o-mini fallback support.
"""
import os
import base64
import logging
from abc import ABC, abstractmethod
from pathlib import Path
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


# Common prompt for image analysis
IMAGE_ANALYSIS_PROMPT = """この画像を分析してください。以下の2つの情報を日本語で提供してください：

1. 【画像の説明】
画像の内容を詳しく説明してください。何が表示されているか、画面のレイアウト、重要な要素などを記述してください。

2. 【テキスト抽出】
画像内に表示されているテキスト（ボタンのラベル、メニュー項目、エラーメッセージ、コード、入力フィールドの内容など）をできる限り正確に抽出してください。

以下の形式で回答してください：
---
【画像の説明】
（ここに説明を記述）

【テキスト抽出】
（ここに抽出したテキストを記述）
---"""


@dataclass
class ImageAnalysis:
    """Represents the analysis result of an image."""
    image_path: str
    description: str
    extracted_text: str


def get_image_media_type(image_path: Path) -> str:
    """Get the media type based on file extension."""
    ext = image_path.suffix.lower()
    media_types = {
        '.png': 'image/png',
        '.jpg': 'image/jpeg',
        '.jpeg': 'image/jpeg',
        '.gif': 'image/gif',
        '.webp': 'image/webp',
    }
    return media_types.get(ext, 'image/png')


def encode_image_to_base64(image_path: Path) -> str:
    """Encode an image file to base64."""
    with open(image_path, 'rb') as f:
        return base64.standard_b64encode(f.read()).decode('utf-8')


def parse_analysis_response(response_text: str) -> tuple[str, str]:
    """
    Parse the analysis response to extract description and text.

    Returns:
        Tuple of (description, extracted_text)
    """
    description = ""
    extracted_text = ""

    if "【画像の説明】" in response_text and "【テキスト抽出】" in response_text:
        parts = response_text.split("【テキスト抽出】")
        description_part = parts[0]
        extracted_text_part = parts[1] if len(parts) > 1 else ""

        if "【画像の説明】" in description_part:
            description = description_part.split("【画像の説明】")[1].strip()

        extracted_text = extracted_text_part.strip().strip("---").strip()
    else:
        description = response_text

    return description, extracted_text


class ImageAnalyzerBase(ABC):
    """Abstract base class for image analyzers."""

    @abstractmethod
    def analyze(self, image_path: Path) -> ImageAnalysis:
        """Analyze an image and return the analysis result."""
        pass

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Return the name of the API provider."""
        pass


class AnthropicAnalyzer(ImageAnalyzerBase):
    """Image analyzer using Anthropic Claude API."""

    def __init__(self):
        import anthropic
        self.client = anthropic.Anthropic()
        logger.info("Initialized Anthropic Claude analyzer (claude-sonnet-4-20250514)")

    @property
    def provider_name(self) -> str:
        return "Anthropic Claude"

    def analyze(self, image_path: Path) -> ImageAnalysis:
        """Analyze an image using Claude API."""
        image_data = encode_image_to_base64(image_path)
        media_type = get_image_media_type(image_path)

        try:
            message = self.client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=2048,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image",
                                "source": {
                                    "type": "base64",
                                    "media_type": media_type,
                                    "data": image_data,
                                },
                            },
                            {
                                "type": "text",
                                "text": IMAGE_ANALYSIS_PROMPT
                            }
                        ],
                    }
                ],
            )

            response_text = message.content[0].text
            description, extracted_text = parse_analysis_response(response_text)

            logger.info(f"Successfully analyzed image with Claude: {image_path.name}")

            return ImageAnalysis(
                image_path=str(image_path),
                description=description,
                extracted_text=extracted_text
            )

        except Exception as e:
            logger.error(f"Failed to analyze image with Claude {image_path}: {e}")
            return ImageAnalysis(
                image_path=str(image_path),
                description=f"画像解析エラー (Claude): {str(e)}",
                extracted_text=""
            )


class OpenAIAnalyzer(ImageAnalyzerBase):
    """Image analyzer using OpenAI GPT-4o-mini API."""

    def __init__(self):
        from openai import OpenAI
        self.client = OpenAI()
        logger.info("Initialized OpenAI analyzer (gpt-4o-mini)")

    @property
    def provider_name(self) -> str:
        return "OpenAI GPT-4o-mini"

    def analyze(self, image_path: Path) -> ImageAnalysis:
        """Analyze an image using OpenAI API."""
        image_data = encode_image_to_base64(image_path)
        media_type = get_image_media_type(image_path)

        try:
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": IMAGE_ANALYSIS_PROMPT
                            },
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:{media_type};base64,{image_data}"
                                }
                            }
                        ]
                    }
                ],
                max_tokens=2048
            )

            response_text = response.choices[0].message.content
            description, extracted_text = parse_analysis_response(response_text)

            logger.info(f"Successfully analyzed image with OpenAI: {image_path.name}")

            return ImageAnalysis(
                image_path=str(image_path),
                description=description,
                extracted_text=extracted_text
            )

        except Exception as e:
            logger.error(f"Failed to analyze image with OpenAI {image_path}: {e}")
            return ImageAnalysis(
                image_path=str(image_path),
                description=f"画像解析エラー (OpenAI): {str(e)}",
                extracted_text=""
            )


# Global analyzer instance (lazy initialization)
_analyzer: ImageAnalyzerBase | None = None


def _is_valid_api_key(key: str | None) -> bool:
    """Check if an API key looks valid (not empty or placeholder)."""
    if not key:
        return False
    # Skip placeholder values
    placeholder_patterns = ["your_", "your-", "placeholder", "xxx", "sk-xxx"]
    key_lower = key.lower()
    for pattern in placeholder_patterns:
        if pattern in key_lower:
            return False
    # Check minimum length (API keys are typically longer)
    return len(key) > 20


def get_image_analyzer() -> ImageAnalyzerBase:
    """
    Get the appropriate image analyzer based on available API keys.

    Priority:
    1. Anthropic Claude (if ANTHROPIC_API_KEY is set and valid)
    2. OpenAI GPT-4o-mini (if OPENAI_API_KEY is set and valid)

    Returns:
        ImageAnalyzerBase instance

    Raises:
        ValueError: If neither API key is set
    """
    global _analyzer

    if _analyzer is not None:
        return _analyzer

    anthropic_key = os.getenv("ANTHROPIC_API_KEY")
    openai_key = os.getenv("OPENAI_API_KEY")

    if _is_valid_api_key(anthropic_key):
        logger.info("Using Anthropic Claude for image analysis")
        _analyzer = AnthropicAnalyzer()
    elif _is_valid_api_key(openai_key):
        logger.info("Using OpenAI GPT-4o-mini for image analysis")
        _analyzer = OpenAIAnalyzer()
    else:
        raise ValueError(
            "ANTHROPIC_API_KEY or OPENAI_API_KEY must be set in environment variables "
            "(with valid, non-placeholder values)"
        )

    return _analyzer


def analyze_image(image_path: str | Path) -> ImageAnalysis:
    """
    Analyze an image using the available API.

    Args:
        image_path: Path to the image file

    Returns:
        ImageAnalysis containing description and extracted text
    """
    image_path = Path(image_path)
    logger.info(f"Analyzing image: {image_path}")

    analyzer = get_image_analyzer()
    return analyzer.analyze(image_path)


def analyze_images(image_paths: list[str | Path]) -> list[ImageAnalysis]:
    """
    Analyze multiple images.

    Args:
        image_paths: List of paths to image files

    Returns:
        List of ImageAnalysis objects
    """
    results = []

    for image_path in image_paths:
        result = analyze_image(image_path)
        results.append(result)

    return results


if __name__ == "__main__":
    # Test with sample images
    image_dir = Path("./temp/images")

    if not image_dir.exists():
        print("No images found. Run excel_parser.py first.")
        exit(1)

    image_files = list(image_dir.glob("*.png"))

    if not image_files:
        print("No PNG images found in temp/images")
        exit(1)

    print(f"Found {len(image_files)} images to analyze")

    try:
        analyzer = get_image_analyzer()
        print(f"Using: {analyzer.provider_name}")
    except ValueError as e:
        print(f"Error: {e}")
        exit(1)

    # Analyze first image only for testing
    result = analyze_image(image_files[0])

    print(f"\n{'='*60}")
    print(f"Image: {result.image_path}")
    print(f"\n【説明】\n{result.description}")
    print(f"\n【抽出テキスト】\n{result.extracted_text}")
