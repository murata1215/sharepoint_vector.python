"""
PowerPoint (.pptx) parser module.
"""
import logging
from pathlib import Path
from typing import Generator

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from document_models import ParsedDocument, ContentSection, ImageData

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def parse_pptx(pptx_path: str | Path, image_output_dir: str | Path) -> ParsedDocument:
    """
    Parse a PowerPoint presentation and extract text and images.

    Args:
        pptx_path: Path to the .pptx file
        image_output_dir: Directory to save extracted images

    Returns:
        ParsedDocument containing all extracted data
    """
    pptx_path = Path(pptx_path)
    image_output_dir = Path(image_output_dir)
    image_output_dir.mkdir(parents=True, exist_ok=True)

    logger.info(f"Parsing PowerPoint file: {pptx_path}")

    prs = Presentation(pptx_path)
    sections = []

    for slide_idx, slide in enumerate(prs.slides, start=1):
        slide_name = f"Slide {slide_idx}"
        slide_texts = []
        slide_images = []
        image_count = 0

        for shape in slide.shapes:
            # Extract text from text frames
            if shape.has_text_frame:
                for paragraph in shape.text_frame.paragraphs:
                    text = paragraph.text.strip()
                    if text:
                        slide_texts.append(text)

            # Extract text from tables
            if shape.has_table:
                for row in shape.table.rows:
                    for cell in row.cells:
                        text = cell.text.strip()
                        if text:
                            slide_texts.append(text)

            # Extract images
            if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                try:
                    image = shape.image
                    image_bytes = image.blob
                    ext = image.ext or "png"

                    image_filename = f"{pptx_path.stem}_slide{slide_idx:02d}_img{image_count:03d}.{ext}"
                    image_path = image_output_dir / image_filename

                    with open(image_path, 'wb') as f:
                        f.write(image_bytes)

                    slide_images.append(ImageData(
                        section_name=slide_name,
                        image_path=str(image_path),
                        position=image_count,
                        original_name=getattr(image, 'filename', '') or ""
                    ))

                    logger.info(f"  Extracted image: {image_filename}")
                    image_count += 1

                except Exception as e:
                    logger.warning(f"  Failed to extract image from slide {slide_idx}: {e}")

        logger.info(f"  Slide {slide_idx}: {len(slide_texts)} text items, {len(slide_images)} images")

        section = ContentSection(
            name=slide_name,
            text_content="\n".join(slide_texts),
            images=slide_images
        )
        sections.append(section)

    logger.info(f"  Total: {len(sections)} slides")

    return ParsedDocument(
        file_path=str(pptx_path),
        document_type="powerpoint",
        sections=sections
    )


def parse_pptx_directory(
    input_dir: str | Path,
    image_output_dir: str | Path
) -> Generator[ParsedDocument, None, None]:
    """
    Parse all PowerPoint files in a directory.

    Args:
        input_dir: Directory containing PowerPoint files
        image_output_dir: Directory to save extracted images

    Yields:
        ParsedDocument for each PowerPoint file found
    """
    input_dir = Path(input_dir)

    for pptx_file in input_dir.glob("*.pptx"):
        if pptx_file.name.startswith("~$"):  # Skip temp files
            continue

        try:
            yield parse_pptx(pptx_file, image_output_dir)
        except Exception as e:
            logger.error(f"Failed to parse {pptx_file}: {e}")


if __name__ == "__main__":
    # Test with sample PowerPoint file
    input_dir = Path("./input")
    image_dir = Path("./temp/images")

    for doc in parse_pptx_directory(input_dir, image_dir):
        print(f"\n{'='*60}")
        print(f"File: {doc.file_path}")
        print(f"Type: {doc.document_type}")

        for section in doc.sections:
            print(f"\n  Section: {section.name}")
            print(f"    Text length: {len(section.text_content)} chars")
            print(f"    Images: {len(section.images)}")
            if section.text_content:
                preview = section.text_content[:100].replace('\n', ' ')
                print(f"    Preview: {preview}...")
