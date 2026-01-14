"""
Database module using SQLite for document and vector storage.
"""
import json
import sqlite3
import logging
from pathlib import Path
from dataclasses import dataclass
from typing import Generator

import numpy as np

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


@dataclass
class DocumentRecord:
    """Represents a document record in the database."""
    id: int
    file_path: str
    sheet_name: str
    content_type: str  # "text" or "image_description"
    content: str
    image_path: str | None
    embedding: np.ndarray | None


class VectorDatabase:
    """SQLite-based vector database for document storage and search."""

    def __init__(self, db_path: str | Path = "./data/documents.db"):
        """
        Initialize the database.

        Args:
            db_path: Path to the SQLite database file
        """
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self):
        """Initialize the database schema."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS documents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    file_path TEXT NOT NULL,
                    sheet_name TEXT NOT NULL,
                    content_type TEXT NOT NULL,
                    content TEXT NOT NULL,
                    image_path TEXT,
                    embedding BLOB,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Create index for faster lookups
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_file_path ON documents(file_path)
            """)

            conn.commit()

        logger.info(f"Database initialized at {self.db_path}")

    def _serialize_embedding(self, embedding: np.ndarray) -> bytes:
        """Serialize numpy array to bytes for storage."""
        return embedding.tobytes()

    def _deserialize_embedding(self, data: bytes) -> np.ndarray:
        """Deserialize bytes back to numpy array."""
        return np.frombuffer(data, dtype=np.float64)

    def add_document(
        self,
        file_path: str,
        sheet_name: str,
        content_type: str,
        content: str,
        embedding: np.ndarray,
        image_path: str | None = None
    ) -> int:
        """
        Add a document to the database.

        Args:
            file_path: Path to the source Excel file
            sheet_name: Name of the sheet
            content_type: Type of content ("text" or "image_description")
            content: The text content
            embedding: The embedding vector
            image_path: Path to the image (if content_type is "image_description")

        Returns:
            The ID of the inserted document
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                """
                INSERT INTO documents (file_path, sheet_name, content_type, content, image_path, embedding)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    file_path,
                    sheet_name,
                    content_type,
                    content,
                    image_path,
                    self._serialize_embedding(embedding)
                )
            )
            conn.commit()
            return cursor.lastrowid

    def add_documents_batch(self, documents: list[dict]) -> list[int]:
        """
        Add multiple documents in a batch.

        Args:
            documents: List of document dictionaries with keys:
                       file_path, sheet_name, content_type, content, embedding, image_path (optional)

        Returns:
            List of inserted document IDs
        """
        ids = []
        with sqlite3.connect(self.db_path) as conn:
            for doc in documents:
                cursor = conn.execute(
                    """
                    INSERT INTO documents (file_path, sheet_name, content_type, content, image_path, embedding)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        doc['file_path'],
                        doc['sheet_name'],
                        doc['content_type'],
                        doc['content'],
                        doc.get('image_path'),
                        self._serialize_embedding(doc['embedding'])
                    )
                )
                ids.append(cursor.lastrowid)
            conn.commit()

        logger.info(f"Added {len(ids)} documents to database")
        return ids

    def get_all_documents(self) -> Generator[DocumentRecord, None, None]:
        """
        Get all documents from the database.

        Yields:
            DocumentRecord objects
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                "SELECT id, file_path, sheet_name, content_type, content, image_path, embedding FROM documents"
            )

            for row in cursor:
                yield DocumentRecord(
                    id=row[0],
                    file_path=row[1],
                    sheet_name=row[2],
                    content_type=row[3],
                    content=row[4],
                    image_path=row[5],
                    embedding=self._deserialize_embedding(row[6]) if row[6] else None
                )

    def get_documents_with_embeddings(self) -> list[tuple[DocumentRecord, np.ndarray]]:
        """
        Get all documents with their embeddings loaded.

        Returns:
            List of (DocumentRecord, embedding) tuples
        """
        results = []

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                "SELECT id, file_path, sheet_name, content_type, content, image_path, embedding FROM documents WHERE embedding IS NOT NULL"
            )

            for row in cursor:
                doc = DocumentRecord(
                    id=row[0],
                    file_path=row[1],
                    sheet_name=row[2],
                    content_type=row[3],
                    content=row[4],
                    image_path=row[5],
                    embedding=None
                )
                embedding = self._deserialize_embedding(row[6])
                results.append((doc, embedding))

        return results

    def search(
        self,
        query_embedding: np.ndarray,
        top_k: int = 5
    ) -> list[tuple[DocumentRecord, float]]:
        """
        Search for similar documents using cosine similarity.

        Args:
            query_embedding: The query embedding vector
            top_k: Number of results to return

        Returns:
            List of (DocumentRecord, similarity_score) tuples, sorted by score descending
        """
        documents_with_embeddings = self.get_documents_with_embeddings()

        if not documents_with_embeddings:
            return []

        # Calculate similarities
        results = []
        for doc, embedding in documents_with_embeddings:
            similarity = self._cosine_similarity(query_embedding, embedding)
            results.append((doc, similarity))

        # Sort by similarity descending
        results.sort(key=lambda x: x[1], reverse=True)

        return results[:top_k]

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Calculate cosine similarity between two vectors."""
        dot_product = np.dot(vec1, vec2)
        norm1 = np.linalg.norm(vec1)
        norm2 = np.linalg.norm(vec2)

        if norm1 == 0 or norm2 == 0:
            return 0.0

        return float(dot_product / (norm1 * norm2))

    def delete_by_file_path(self, file_path: str) -> int:
        """
        Delete all documents from a specific file.

        Args:
            file_path: Path to the file to delete

        Returns:
            Number of deleted documents
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                "DELETE FROM documents WHERE file_path = ?",
                (file_path,)
            )
            conn.commit()
            return cursor.rowcount

    def clear(self):
        """Clear all documents from the database."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("DELETE FROM documents")
            conn.commit()

        logger.info("Database cleared")

    def get_stats(self) -> dict:
        """Get database statistics."""
        with sqlite3.connect(self.db_path) as conn:
            total = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
            text_count = conn.execute(
                "SELECT COUNT(*) FROM documents WHERE content_type = 'text'"
            ).fetchone()[0]
            image_count = conn.execute(
                "SELECT COUNT(*) FROM documents WHERE content_type = 'image_description'"
            ).fetchone()[0]
            files = conn.execute(
                "SELECT COUNT(DISTINCT file_path) FROM documents"
            ).fetchone()[0]

        return {
            "total_documents": total,
            "text_documents": text_count,
            "image_descriptions": image_count,
            "unique_files": files
        }


if __name__ == "__main__":
    # Test database operations
    db = VectorDatabase("./data/test_documents.db")

    # Clear any existing data
    db.clear()

    # Add test documents
    test_embedding = np.random.rand(1536)

    doc_id = db.add_document(
        file_path="test.xlsx",
        sheet_name="Sheet1",
        content_type="text",
        content="これはテストドキュメントです",
        embedding=test_embedding
    )

    print(f"Added document with ID: {doc_id}")

    # Get stats
    stats = db.get_stats()
    print(f"Database stats: {stats}")

    # Test search
    query_embedding = np.random.rand(1536)
    results = db.search(query_embedding, top_k=5)

    print(f"\nSearch results: {len(results)}")
    for doc, score in results:
        print(f"  [{score:.4f}] {doc.file_path} - {doc.sheet_name}: {doc.content[:50]}...")

    # Cleanup
    import os
    os.remove("./data/test_documents.db")
    print("\nTest completed and cleaned up")
