"""
Common data models for document parsing.
Shared across all document format parsers (Excel, Word, PowerPoint, PDF).
"""
from dataclasses import dataclass, field


@dataclass
class ImageData:
    """Represents an extracted image from a document."""
    section_name: str
    image_path: str
    position: int
    original_name: str = ""


@dataclass
class ContentSection:
    """
    Represents a section of a document.
    - Excel: Sheet
    - Word: Document (single section)
    - PowerPoint: Slide
    - PDF: Page
    """
    name: str
    text_content: str = ""
    images: list[ImageData] = field(default_factory=list)


@dataclass
class ParsedDocument:
    """Represents a fully parsed document."""
    file_path: str
    document_type: str  # "excel", "word", "powerpoint", "pdf"
    sections: list[ContentSection] = field(default_factory=list)
