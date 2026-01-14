"""
Unified document parser that handles multiple file formats.
Supports: Excel (.xlsx), Word (.docx), PowerPoint (.pptx), PDF (.pdf)
"""
import logging
from pathlib import Path
from typing import Generator, Callable

from document_models import ParsedDocument

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Lazy imports to avoid loading all libraries at startup
_parsers: dict[str, Callable] | None = None


def _get_parsers() -> dict[str, Callable]:
    """Get parser functions lazily."""
    global _parsers

    if _parsers is None:
        from excel_parser import parse_excel_to_document
        from word_parser import parse_word
        from pptx_parser import parse_pptx
        from pdf_parser import parse_pdf

        _parsers = {
            '.xlsx': parse_excel_to_document,
            '.docx': parse_word,
            '.pptx': parse_pptx,
            '.pdf': parse_pdf,
        }

    return _parsers


def get_supported_extensions() -> list[str]:
    """Get list of supported file extensions."""
    return list(_get_parsers().keys())


def is_supported(file_path: str | Path) -> bool:
    """Check if a file format is supported."""
    ext = Path(file_path).suffix.lower()
    return ext in _get_parsers()


def parse_document(file_path: str | Path, image_output_dir: str | Path) -> ParsedDocument | None:
    """
    Parse a document based on its file extension.

    Args:
        file_path: Path to the document
        image_output_dir: Directory to save extracted images

    Returns:
        ParsedDocument or None if format is not supported
    """
    file_path = Path(file_path)
    ext = file_path.suffix.lower()

    parsers = _get_parsers()

    if ext not in parsers:
        logger.warning(f"Unsupported file format: {ext}")
        return None

    parser_func = parsers[ext]
    return parser_func(file_path, image_output_dir)


def parse_directory(
    input_dir: str | Path,
    image_output_dir: str | Path
) -> Generator[ParsedDocument, None, None]:
    """
    Parse all supported documents in a directory.

    Args:
        input_dir: Directory containing documents
        image_output_dir: Directory to save extracted images

    Yields:
        ParsedDocument for each supported document found
    """
    input_dir = Path(input_dir)
    image_output_dir = Path(image_output_dir)

    parsers = _get_parsers()

    # Collect all supported files
    for ext in parsers.keys():
        for file_path in input_dir.glob(f"*{ext}"):
            # Skip temp files (Office creates ~$ prefixed files)
            if file_path.name.startswith("~$"):
                continue

            try:
                logger.info(f"Parsing {file_path.suffix.upper()} file: {file_path.name}")
                doc = parse_document(file_path, image_output_dir)
                if doc:
                    yield doc
            except Exception as e:
                logger.error(f"Failed to parse {file_path}: {e}")


if __name__ == "__main__":
    # Test parsing all supported formats
    input_dir = Path("./input")
    image_dir = Path("./temp/images")

    print(f"Supported formats: {get_supported_extensions()}")
    print(f"\nScanning directory: {input_dir}")

    for doc in parse_directory(input_dir, image_dir):
        print(f"\n{'='*60}")
        print(f"File: {doc.file_path}")
        print(f"Type: {doc.document_type}")
        print(f"Sections: {len(doc.sections)}")

        for section in doc.sections:
            text_len = len(section.text_content)
            img_count = len(section.images)
            print(f"  - {section.name}: {text_len} chars, {img_count} images")
