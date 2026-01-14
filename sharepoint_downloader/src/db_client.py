"""PostgreSQL database client for SharePoint documents"""
import psycopg2
from psycopg2.extras import RealDictCursor
from typing import Optional
from dataclasses import dataclass

from . import config


@dataclass
class DocumentRecord:
    """Document record from sp_documents table"""
    id: int
    unique_id: str
    file_name: str
    file_path: str
    file_type: str
    file_size: int
    site_url: str
    vector_status: str


class DatabaseClient:
    """PostgreSQL client for sp_documents operations"""

    def __init__(self):
        self.conn = None
        self.cursor = None

    def connect(self) -> bool:
        """Establish database connection"""
        try:
            self.conn = psycopg2.connect(
                host=config.DB_HOST,
                port=config.DB_PORT,
                database=config.DB_NAME,
                user=config.DB_USER,
                password=config.DB_PASSWORD
            )
            self.cursor = self.conn.cursor(cursor_factory=RealDictCursor)
            print(f"Connected to PostgreSQL: {config.DB_HOST}:{config.DB_PORT}/{config.DB_NAME}")
            return True
        except Exception as e:
            print(f"Database connection failed: {e}")
            return False

    def disconnect(self):
        """Close database connection"""
        if self.cursor:
            self.cursor.close()
        if self.conn:
            self.conn.close()
        print("Database connection closed")

    def get_pending_documents(
        self,
        limit: int = 100,
        site_url: Optional[str] = None
    ) -> list[DocumentRecord]:
        """
        Get documents that need vectorization

        Args:
            limit: Maximum number of documents to return
            site_url: Filter by specific site URL (optional)

        Returns:
            List of DocumentRecord objects
        """
        extensions = tuple(ext.lstrip('.') for ext in config.TARGET_EXTENSIONS)

        query = """
            SELECT
                d.id,
                d.unique_id,
                d.file_name,
                d.file_path,
                d.file_type,
                d.file_size,
                s.site_url,
                d.vector_status
            FROM sp_documents d
            JOIN sp_libraries l ON d.library_id = l.id
            JOIN sp_sites s ON l.site_id = s.id
            WHERE d.is_folder = FALSE
              AND d.vector_status = 'pending'
              AND d.file_type IN %s
        """

        params = [extensions]

        if site_url:
            query += " AND s.site_url = %s"
            params.append(site_url)

        query += " ORDER BY d.sp_modified DESC LIMIT %s"
        params.append(limit)

        try:
            self.cursor.execute(query, params)
            rows = self.cursor.fetchall()

            documents = []
            for row in rows:
                documents.append(DocumentRecord(
                    id=row['id'],
                    unique_id=str(row['unique_id']),
                    file_name=row['file_name'],
                    file_path=row['file_path'],
                    file_type=row['file_type'],
                    file_size=row['file_size'] or 0,
                    site_url=row['site_url'],
                    vector_status=row['vector_status']
                ))

            return documents
        except Exception as e:
            print(f"Query failed: {e}")
            return []

    def update_vector_status(
        self,
        doc_id: int,
        status: str,
        embedding: Optional[bytes] = None
    ) -> bool:
        """
        Update document vector status

        Args:
            doc_id: Document ID
            status: New status (pending/processing/completed/error)
            embedding: Optional vector embedding data

        Returns:
            True if update successful
        """
        try:
            if embedding:
                query = """
                    UPDATE sp_documents
                    SET vector_status = %s,
                        embedding = %s,
                        vector_updated_at = CURRENT_TIMESTAMP,
                        needs_reindex = FALSE
                    WHERE id = %s
                """
                self.cursor.execute(query, (status, embedding, doc_id))
            else:
                query = """
                    UPDATE sp_documents
                    SET vector_status = %s,
                        vector_updated_at = CURRENT_TIMESTAMP
                    WHERE id = %s
                """
                self.cursor.execute(query, (status, doc_id))

            self.conn.commit()
            return True
        except Exception as e:
            print(f"Update failed for doc {doc_id}: {e}")
            self.conn.rollback()
            return False

    def get_document_stats(self) -> dict:
        """Get document vectorization statistics"""
        try:
            query = """
                SELECT
                    vector_status,
                    COUNT(*) as count
                FROM sp_documents
                WHERE is_folder = FALSE
                GROUP BY vector_status
            """
            self.cursor.execute(query)
            rows = self.cursor.fetchall()

            stats = {row['vector_status']: row['count'] for row in rows}
            return stats
        except Exception as e:
            print(f"Stats query failed: {e}")
            return {}

    def get_document_by_id(self, doc_id: int) -> Optional[DocumentRecord]:
        """Get a single document by ID"""
        query = """
            SELECT
                d.id,
                d.unique_id,
                d.file_name,
                d.file_path,
                d.file_type,
                d.file_size,
                s.site_url,
                d.vector_status
            FROM sp_documents d
            JOIN sp_libraries l ON d.library_id = l.id
            JOIN sp_sites s ON l.site_id = s.id
            WHERE d.id = %s
        """
        try:
            self.cursor.execute(query, (doc_id,))
            row = self.cursor.fetchone()
            if row:
                return DocumentRecord(
                    id=row['id'],
                    unique_id=str(row['unique_id']),
                    file_name=row['file_name'],
                    file_path=row['file_path'],
                    file_type=row['file_type'],
                    file_size=row['file_size'] or 0,
                    site_url=row['site_url'],
                    vector_status=row['vector_status']
                )
            return None
        except Exception as e:
            print(f"Query failed: {e}")
            return None
