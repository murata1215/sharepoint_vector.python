"""
Vectorization processor - integrates document parsing and embedding generation.
Uses document_vector's parsers and OpenAI embeddings.
"""
import sys
from pathlib import Path
from typing import Optional

import numpy as np
from openai import OpenAI
from dotenv import load_dotenv

# Add document_vector/src to path for importing parsers
DOCUMENT_VECTOR_SRC_PATH = Path(__file__).parent.parent.parent / 'document_vector' / 'src'
sys.path.insert(0, str(DOCUMENT_VECTOR_SRC_PATH))

from document_parser import parse_document
from document_models import ParsedDocument

# Load environment
load_dotenv(Path(__file__).parent.parent.parent / '.env')

# Embedding configuration
EMBEDDING_MODEL = "text-embedding-3-small"
EMBEDDING_DIMENSIONS = 1536
MAX_CHARS_PER_CHUNK = 6000  # Conservative limit for Japanese text (multiple tokens per char)

# Temp directory for extracted images
IMAGE_OUTPUT_DIR = Path(__file__).parent.parent / 'temp' / 'images'


class VectorizeProcessor:
    """Process documents and generate embeddings for PostgreSQL storage"""

    def __init__(self):
        self.client = OpenAI()

    def process_file(self, file_path: Path) -> Optional[bytes]:
        """
        Process a file and return embedding as bytes.

        Args:
            file_path: Path to the document file

        Returns:
            Embedding as bytes (for BYTEA storage), or None if failed
        """
        try:
            # Ensure image output directory exists
            IMAGE_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

            # Parse document using document_vector's parser
            parsed = parse_document(str(file_path), str(IMAGE_OUTPUT_DIR))

            if not parsed:
                print(f"Failed to parse: {file_path}")
                return None

            # Extract all text from sections
            all_text = self._extract_text(parsed)

            if not all_text.strip():
                print(f"No text content in: {file_path}")
                return None

            # Truncate if too long (for embedding API limits)
            if len(all_text) > MAX_CHARS_PER_CHUNK:
                all_text = all_text[:MAX_CHARS_PER_CHUNK]
                print(f"  Truncated text to {MAX_CHARS_PER_CHUNK} chars")

            # Generate embedding
            embedding = self._create_embedding(all_text)

            if embedding is None:
                return None

            # Convert to bytes for database storage
            return embedding.tobytes()

        except Exception as e:
            print(f"Error processing {file_path}: {e}")
            return None

    def _extract_text(self, parsed: ParsedDocument) -> str:
        """Extract all text content from parsed document"""
        texts = []

        for section in parsed.sections:
            if section.text_content.strip():
                # Add section header for context
                header = f"[{section.name}]"
                texts.append(f"{header}\n{section.text_content}")

        return "\n\n".join(texts)

    def _create_embedding(self, text: str) -> Optional[np.ndarray]:
        """Create embedding using OpenAI API"""
        try:
            response = self.client.embeddings.create(
                model=EMBEDDING_MODEL,
                input=text
            )
            return np.array(response.data[0].embedding)
        except Exception as e:
            print(f"Embedding creation failed: {e}")
            return None

    def embedding_from_bytes(self, data: bytes) -> np.ndarray:
        """Convert bytes back to numpy array"""
        return np.frombuffer(data, dtype=np.float64)

    def cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Calculate cosine similarity between two vectors"""
        dot_product = np.dot(vec1, vec2)
        norm1 = np.linalg.norm(vec1)
        norm2 = np.linalg.norm(vec2)

        if norm1 == 0 or norm2 == 0:
            return 0.0

        return float(dot_product / (norm1 * norm2))


if __name__ == "__main__":
    # Test with a sample file
    import sys

    if len(sys.argv) < 2:
        print("Usage: python vectorize_processor.py <file_path>")
        sys.exit(1)

    processor = VectorizeProcessor()
    file_path = Path(sys.argv[1])

    if not file_path.exists():
        print(f"File not found: {file_path}")
        sys.exit(1)

    print(f"Processing: {file_path}")
    embedding_bytes = processor.process_file(file_path)

    if embedding_bytes:
        print(f"Success! Embedding size: {len(embedding_bytes)} bytes")
        # Verify conversion
        embedding = processor.embedding_from_bytes(embedding_bytes)
        print(f"Embedding dimensions: {len(embedding)}")
    else:
        print("Failed to create embedding")
