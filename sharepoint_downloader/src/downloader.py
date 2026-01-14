"""SharePoint document downloader - orchestrates DB and SharePoint operations"""
import shutil
from pathlib import Path
from typing import Optional
from dataclasses import dataclass

from .db_client import DatabaseClient, DocumentRecord
from .sp_client import SharePointClient
from . import config


@dataclass
class DownloadResult:
    """Result of a download operation"""
    doc_id: int
    file_name: str
    local_path: Optional[Path]
    success: bool
    error_message: str = ""


class SharePointDownloader:
    """
    Downloads pending documents from SharePoint based on database records.

    Flow:
    1. Query PostgreSQL for documents with vector_status='pending'
    2. Download each file from SharePoint to temp directory
    3. Update vector_status to 'processing'
    4. Return list of downloaded files for vectorization
    """

    def __init__(self):
        self.db = DatabaseClient()
        self.sp_clients: dict[str, SharePointClient] = {}  # Cache by site URL

    def _get_sp_client(self, site_url: str) -> SharePointClient:
        """Get or create SharePoint client for a site"""
        if site_url not in self.sp_clients:
            client = SharePointClient(site_url)
            if client.connect():
                self.sp_clients[site_url] = client
            else:
                raise ConnectionError(f"Failed to connect to {site_url}")
        return self.sp_clients[site_url]

    def connect(self) -> bool:
        """Initialize database connection"""
        return self.db.connect()

    def disconnect(self):
        """Close all connections"""
        self.db.disconnect()
        for client in self.sp_clients.values():
            client.disconnect()
        self.sp_clients.clear()

    def get_pending_count(self, site_url: Optional[str] = None) -> int:
        """Get count of pending documents"""
        docs = self.db.get_pending_documents(limit=100000, site_url=site_url)
        return len(docs)

    def get_stats(self) -> dict:
        """Get vectorization statistics"""
        return self.db.get_document_stats()

    def download_pending(
        self,
        limit: int = 10,
        site_url: Optional[str] = None,
        clean_temp: bool = True
    ) -> list[DownloadResult]:
        """
        Download pending documents from SharePoint

        Args:
            limit: Maximum number of documents to download
            site_url: Filter by specific site URL
            clean_temp: Clear temp directory before downloading

        Returns:
            List of DownloadResult objects
        """
        # Clean temp directory if requested
        if clean_temp and config.TEMP_DIR.exists():
            shutil.rmtree(config.TEMP_DIR)
        config.TEMP_DIR.mkdir(parents=True, exist_ok=True)

        # Get pending documents from database
        documents = self.db.get_pending_documents(limit=limit, site_url=site_url)

        if not documents:
            print("No pending documents found")
            return []

        print(f"Found {len(documents)} pending documents")

        results = []
        for doc in documents:
            result = self._download_document(doc)
            results.append(result)

            if result.success:
                # Update status to processing
                self.db.update_vector_status(doc.id, 'processing')

        # Summary
        success_count = sum(1 for r in results if r.success)
        print(f"\nDownload complete: {success_count}/{len(results)} successful")

        return results

    def _download_document(self, doc: DocumentRecord) -> DownloadResult:
        """Download a single document"""
        try:
            # Get SharePoint client for the document's site
            sp_client = self._get_sp_client(doc.site_url)

            # Create local path preserving some structure
            # Use doc ID to ensure uniqueness
            safe_filename = f"{doc.id}_{doc.file_name}"
            local_path = config.TEMP_DIR / safe_filename

            print(f"Downloading: {doc.file_name} ({doc.file_size:,} bytes)...", end=" ")

            # Download file
            success = sp_client.download_file(
                file_path=doc.file_path,
                local_path=local_path,
                site_url=doc.site_url
            )

            if success:
                print("OK")
                return DownloadResult(
                    doc_id=doc.id,
                    file_name=doc.file_name,
                    local_path=local_path,
                    success=True
                )
            else:
                print("FAILED")
                return DownloadResult(
                    doc_id=doc.id,
                    file_name=doc.file_name,
                    local_path=None,
                    success=False,
                    error_message="Download failed"
                )

        except Exception as e:
            print(f"ERROR: {e}")
            return DownloadResult(
                doc_id=doc.id,
                file_name=doc.file_name,
                local_path=None,
                success=False,
                error_message=str(e)
            )

    def mark_error(self, doc_id: int, error_message: str = ""):
        """Mark a document as error status"""
        self.db.update_vector_status(doc_id, 'error')

    def mark_completed(self, doc_id: int, embedding: bytes):
        """Mark a document as completed with embedding data"""
        self.db.update_vector_status(doc_id, 'completed', embedding)

    def reset_processing_status(self):
        """Reset all 'processing' documents back to 'pending'"""
        try:
            query = """
                UPDATE sp_documents
                SET vector_status = 'pending'
                WHERE vector_status = 'processing'
            """
            self.db.cursor.execute(query)
            count = self.db.cursor.rowcount
            self.db.conn.commit()
            print(f"Reset {count} documents from 'processing' to 'pending'")
            return count
        except Exception as e:
            print(f"Reset failed: {e}")
            self.db.conn.rollback()
            return 0
