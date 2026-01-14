"""
Excel parser module for extracting text and images from Excel files.
"""
import logging
from pathlib import Path
from dataclasses import dataclass, field
from typing import Generator

from openpyxl import load_workbook
from PIL import Image
import io

from document_models import ParsedDocument, ContentSection
from document_models import ImageData as UnifiedImageData

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


@dataclass
class CellData:
    """Represents data from a cell."""
    sheet_name: str
    row: int
    column: int
    value: str


@dataclass
class ImageData:
    """Represents an extracted image."""
    sheet_name: str
    image_path: str
    anchor_row: int
    anchor_col: int
    original_name: str


@dataclass
class SheetData:
    """Represents all data from a sheet."""
    name: str
    cells: list[CellData] = field(default_factory=list)
    images: list[ImageData] = field(default_factory=list)

    @property
    def text_content(self) -> str:
        """Get concatenated text content from all cells."""
        texts = [cell.value for cell in self.cells if cell.value]
        return "\n".join(texts)


@dataclass
class ExcelDocument:
    """Represents a parsed Excel document."""
    file_path: str
    sheets: list[SheetData] = field(default_factory=list)


def extract_cell_text(workbook, sheet_name: str) -> list[CellData]:
    """Extract text from all cells in a sheet."""
    cells = []
    sheet = workbook[sheet_name]

    for row_idx, row in enumerate(sheet.iter_rows(), start=1):
        for col_idx, cell in enumerate(row, start=1):
            if cell.value is not None:
                value = str(cell.value).strip()
                if value:
                    cells.append(CellData(
                        sheet_name=sheet_name,
                        row=row_idx,
                        column=col_idx,
                        value=value
                    ))

    return cells


def extract_images(workbook, sheet_name: str, excel_path: Path, output_dir: Path) -> list[ImageData]:
    """Extract images from a sheet and save them to the output directory."""
    images = []
    sheet = workbook[sheet_name]

    output_dir.mkdir(parents=True, exist_ok=True)

    # Get the file stem for naming
    file_stem = excel_path.stem

    for idx, image in enumerate(sheet._images):
        try:
            # Get anchor position
            anchor_row = 1
            anchor_col = 1

            if hasattr(image.anchor, '_from'):
                anchor_row = image.anchor._from.row + 1
                anchor_col = image.anchor._from.col + 1
            elif hasattr(image.anchor, 'row'):
                anchor_row = image.anchor.row + 1
                anchor_col = image.anchor.col + 1

            # Generate unique filename
            safe_sheet_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in sheet_name)
            image_filename = f"{file_stem}_{safe_sheet_name}_img{idx:03d}.png"
            image_path = output_dir / image_filename

            # Extract and save the image
            img_data = image._data()
            if img_data:
                pil_image = Image.open(io.BytesIO(img_data))
                pil_image.save(image_path, "PNG")

                images.append(ImageData(
                    sheet_name=sheet_name,
                    image_path=str(image_path),
                    anchor_row=anchor_row,
                    anchor_col=anchor_col,
                    original_name=getattr(image, 'name', f'image_{idx}')
                ))

                logger.info(f"Extracted image: {image_filename} from sheet '{sheet_name}' at row {anchor_row}, col {anchor_col}")

        except Exception as e:
            logger.warning(f"Failed to extract image {idx} from sheet '{sheet_name}': {e}")

    return images


def parse_excel(excel_path: str | Path, image_output_dir: str | Path) -> ExcelDocument:
    """
    Parse an Excel file and extract all text and images.

    Args:
        excel_path: Path to the Excel file
        image_output_dir: Directory to save extracted images

    Returns:
        ExcelDocument containing all extracted data
    """
    excel_path = Path(excel_path)
    image_output_dir = Path(image_output_dir)

    logger.info(f"Parsing Excel file: {excel_path}")

    workbook = load_workbook(excel_path, data_only=True)

    document = ExcelDocument(file_path=str(excel_path))

    for sheet_name in workbook.sheetnames:
        logger.info(f"Processing sheet: {sheet_name}")

        # Extract cells
        cells = extract_cell_text(workbook, sheet_name)
        logger.info(f"  Found {len(cells)} cells with text")

        # Extract images
        images = extract_images(workbook, sheet_name, excel_path, image_output_dir)
        logger.info(f"  Found {len(images)} images")

        sheet_data = SheetData(
            name=sheet_name,
            cells=cells,
            images=images
        )

        document.sheets.append(sheet_data)

    workbook.close()

    return document


def parse_excel_directory(input_dir: str | Path, image_output_dir: str | Path) -> Generator[ExcelDocument, None, None]:
    """
    Parse all Excel files in a directory.

    Args:
        input_dir: Directory containing Excel files
        image_output_dir: Directory to save extracted images

    Yields:
        ExcelDocument for each Excel file found
    """
    input_dir = Path(input_dir)

    for excel_file in input_dir.glob("*.xlsx"):
        if excel_file.name.startswith("~$"):  # Skip temp files
            continue

        try:
            yield parse_excel(excel_file, image_output_dir)
        except Exception as e:
            logger.error(f"Failed to parse {excel_file}: {e}")


def parse_excel_to_document(excel_path: str | Path, image_output_dir: str | Path) -> ParsedDocument:
    """
    Parse an Excel file and return as ParsedDocument (unified format).

    Args:
        excel_path: Path to the Excel file
        image_output_dir: Directory to save extracted images

    Returns:
        ParsedDocument containing all extracted data
    """
    # Use existing parser
    excel_doc = parse_excel(excel_path, image_output_dir)

    # Convert to unified format
    sections = []
    for sheet in excel_doc.sheets:
        # Convert images to unified format
        unified_images = [
            UnifiedImageData(
                section_name=img.sheet_name,
                image_path=img.image_path,
                position=idx,
                original_name=img.original_name
            )
            for idx, img in enumerate(sheet.images)
        ]

        section = ContentSection(
            name=sheet.name,
            text_content=sheet.text_content,
            images=unified_images
        )
        sections.append(section)

    return ParsedDocument(
        file_path=excel_doc.file_path,
        document_type="excel",
        sections=sections
    )


if __name__ == "__main__":
    # Test with sample Excel file
    input_dir = Path("./input")
    image_dir = Path("./temp/images")

    for doc in parse_excel_directory(input_dir, image_dir):
        print(f"\n{'='*60}")
        print(f"File: {doc.file_path}")

        for sheet in doc.sheets:
            print(f"\n  Sheet: {sheet.name}")
            print(f"    Cells with text: {len(sheet.cells)}")
            print(f"    Images: {len(sheet.images)}")

            # Print first few cells
            for cell in sheet.cells[:5]:
                print(f"      [{cell.row},{cell.column}]: {cell.value[:50]}...")

            # Print image info
            for img in sheet.images:
                print(f"      Image: {img.image_path} at ({img.anchor_row}, {img.anchor_col})")
