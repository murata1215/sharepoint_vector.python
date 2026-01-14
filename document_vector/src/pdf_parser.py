"""
PDF (.pdf) parser module using PyMuPDF (fitz).
"""
import logging
from pathlib import Path
from typing import Generator

import fitz  # PyMuPDF
from document_models import ParsedDocument, ContentSection, ImageData

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def parse_pdf(pdf_path: str | Path, image_output_dir: str | Path) -> ParsedDocument:
    """
    Parse a PDF document and extract text and images.

    Args:
        pdf_path: Path to the .pdf file
        image_output_dir: Directory to save extracted images

    Returns:
        ParsedDocument containing all extracted data
    """
    pdf_path = Path(pdf_path)
    image_output_dir = Path(image_output_dir)
    image_output_dir.mkdir(parents=True, exist_ok=True)

    logger.info(f"Parsing PDF file: {pdf_path}")

    doc = fitz.open(pdf_path)
    sections = []

    for page_num in range(len(doc)):
        page = doc.load_page(page_num)
        page_name = f"Page {page_num + 1}"

        # Extract text
        text = page.get_text("text").strip()

        # Extract images
        images = []
        image_list = page.get_images(full=True)

        for img_idx, img_info in enumerate(image_list):
            xref = img_info[0]

            try:
                base_image = doc.extract_image(xref)
                image_bytes = base_image["image"]
                image_ext = base_image["ext"]

                image_filename = f"{pdf_path.stem}_page{page_num + 1:03d}_img{img_idx:03d}.{image_ext}"
                image_path = image_output_dir / image_filename

                with open(image_path, 'wb') as f:
                    f.write(image_bytes)

                images.append(ImageData(
                    section_name=page_name,
                    image_path=str(image_path),
                    position=img_idx,
                    original_name=""
                ))

                logger.info(f"  Extracted image: {image_filename}")

            except Exception as e:
                logger.warning(f"  Failed to extract image {img_idx} from page {page_num + 1}: {e}")

        logger.info(f"  Page {page_num + 1}: {len(text)} chars, {len(images)} images")

        section = ContentSection(
            name=page_name,
            text_content=text,
            images=images
        )
        sections.append(section)

    doc.close()

    logger.info(f"  Total: {len(sections)} pages")

    return ParsedDocument(
        file_path=str(pdf_path),
        document_type="pdf",
        sections=sections
    )


def parse_pdf_directory(
    input_dir: str | Path,
    image_output_dir: str | Path
) -> Generator[ParsedDocument, None, None]:
    """
    Parse all PDF files in a directory.

    Args:
        input_dir: Directory containing PDF files
        image_output_dir: Directory to save extracted images

    Yields:
        ParsedDocument for each PDF file found
    """
    input_dir = Path(input_dir)

    for pdf_file in input_dir.glob("*.pdf"):
        try:
            yield parse_pdf(pdf_file, image_output_dir)
        except Exception as e:
            logger.error(f"Failed to parse {pdf_file}: {e}")


if __name__ == "__main__":
    # Test with sample PDF file
    input_dir = Path("./input")
    image_dir = Path("./temp/images")

    for doc in parse_pdf_directory(input_dir, image_dir):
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
