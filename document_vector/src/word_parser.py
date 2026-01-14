"""
Word (.docx) parser module.
"""
import logging
from pathlib import Path
from typing import Generator

from docx import Document
from document_models import ParsedDocument, ContentSection, ImageData

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def parse_word(docx_path: str | Path, image_output_dir: str | Path) -> ParsedDocument:
    """
    Parse a Word document and extract text and images.

    Args:
        docx_path: Path to the .docx file
        image_output_dir: Directory to save extracted images

    Returns:
        ParsedDocument containing all extracted data
    """
    docx_path = Path(docx_path)
    image_output_dir = Path(image_output_dir)
    image_output_dir.mkdir(parents=True, exist_ok=True)

    logger.info(f"Parsing Word file: {docx_path}")

    doc = Document(docx_path)

    # Extract text from paragraphs
    paragraphs_text = []
    for para in doc.paragraphs:
        text = para.text.strip()
        if text:
            paragraphs_text.append(text)

    # Extract text from tables
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                text = cell.text.strip()
                if text and text not in paragraphs_text:
                    paragraphs_text.append(text)

    logger.info(f"  Found {len(paragraphs_text)} text paragraphs/cells")

    # Extract images
    images = []
    image_idx = 0

    for rel in doc.part.rels.values():
        if "image" in rel.reltype:
            try:
                image_data = rel.target_part.blob
                # Get extension from content type or target_ref
                content_type = rel.target_part.content_type
                ext = _get_extension_from_content_type(content_type)

                image_filename = f"{docx_path.stem}_img{image_idx:03d}{ext}"
                image_path = image_output_dir / image_filename

                with open(image_path, 'wb') as f:
                    f.write(image_data)

                images.append(ImageData(
                    section_name="Document",
                    image_path=str(image_path),
                    position=image_idx,
                    original_name=Path(rel.target_ref).name if hasattr(rel, 'target_ref') else ""
                ))

                logger.info(f"  Extracted image: {image_filename}")
                image_idx += 1

            except Exception as e:
                logger.warning(f"  Failed to extract image: {e}")

    logger.info(f"  Found {len(images)} images")

    # Create single section for the document
    section = ContentSection(
        name="Document",
        text_content="\n".join(paragraphs_text),
        images=images
    )

    return ParsedDocument(
        file_path=str(docx_path),
        document_type="word",
        sections=[section]
    )


def _get_extension_from_content_type(content_type: str) -> str:
    """Get file extension from MIME content type."""
    type_map = {
        "image/png": ".png",
        "image/jpeg": ".jpg",
        "image/gif": ".gif",
        "image/bmp": ".bmp",
        "image/tiff": ".tiff",
        "image/webp": ".webp",
    }
    return type_map.get(content_type, ".png")


def parse_word_directory(
    input_dir: str | Path,
    image_output_dir: str | Path
) -> Generator[ParsedDocument, None, None]:
    """
    Parse all Word files in a directory.

    Args:
        input_dir: Directory containing Word files
        image_output_dir: Directory to save extracted images

    Yields:
        ParsedDocument for each Word file found
    """
    input_dir = Path(input_dir)

    for docx_file in input_dir.glob("*.docx"):
        if docx_file.name.startswith("~$"):  # Skip temp files
            continue

        try:
            yield parse_word(docx_file, image_output_dir)
        except Exception as e:
            logger.error(f"Failed to parse {docx_file}: {e}")


if __name__ == "__main__":
    # Test with sample Word file
    input_dir = Path("./input")
    image_dir = Path("./temp/images")

    for doc in parse_word_directory(input_dir, image_dir):
        print(f"\n{'='*60}")
        print(f"File: {doc.file_path}")
        print(f"Type: {doc.document_type}")

        for section in doc.sections:
            print(f"\n  Section: {section.name}")
            print(f"    Text length: {len(section.text_content)} chars")
            print(f"    Images: {len(section.images)}")
            if section.text_content:
                print(f"    Preview: {section.text_content[:100]}...")
