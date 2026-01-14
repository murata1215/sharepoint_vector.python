#!/usr/bin/env python3
"""
SharePoint Document Vectorization Pipeline

Full workflow:
1. Query PostgreSQL for documents with vector_status='pending'
2. Download files from SharePoint to temp directory
3. Parse and vectorize each document
4. Update PostgreSQL with embedding and status='completed'
5. Clean up temp files

Usage:
    python run_pipeline.py                    # Process 10 documents
    python run_pipeline.py --limit 50         # Process 50 documents
    python run_pipeline.py --stats            # Show statistics only
    python run_pipeline.py --dry-run          # Download only, no vectorization
"""
import argparse
import sys
import os
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.downloader import SharePointDownloader
from src.vectorize_processor import VectorizeProcessor


def run_pipeline(
    limit: int = 10,
    site_url: str = None,
    dry_run: bool = False,
    keep_files: bool = False
):
    """
    Run the complete download -> vectorize -> update pipeline.

    Args:
        limit: Maximum number of documents to process
        site_url: Filter by specific SharePoint site
        dry_run: If True, only download without vectorization
        keep_files: If True, don't delete temp files after processing
    """
    downloader = SharePointDownloader()
    processor = VectorizeProcessor() if not dry_run else None

    # Connect to database
    if not downloader.connect():
        print("Failed to connect to database")
        return 1

    try:
        # Show initial stats
        stats = downloader.get_stats()
        print("\n=== Initial Statistics ===")
        for status, count in sorted(stats.items()):
            print(f"  {status}: {count:,}")

        # Download pending documents
        print(f"\n=== Downloading (limit: {limit}) ===")
        results = downloader.download_pending(
            limit=limit,
            site_url=site_url,
            clean_temp=not keep_files
        )

        if not results:
            print("No documents to process")
            return 0

        # Filter successful downloads
        downloaded = [r for r in results if r.success]
        print(f"\nSuccessfully downloaded: {len(downloaded)}/{len(results)}")

        if dry_run:
            print("\n[Dry run mode - skipping vectorization]")
            return 0

        # Vectorize and update
        print("\n=== Vectorizing ===")
        success_count = 0
        error_count = 0

        for result in downloaded:
            if not result.local_path or not result.local_path.exists():
                print(f"[{result.doc_id}] File not found, marking as error")
                downloader.mark_error(result.doc_id, "File not found after download")
                error_count += 1
                continue

            print(f"[{result.doc_id}] Processing: {result.file_name}...", end=" ")

            # Generate embedding
            embedding_bytes = processor.process_file(result.local_path)

            if embedding_bytes:
                # Update database with embedding
                downloader.mark_completed(result.doc_id, embedding_bytes)
                print("OK")
                success_count += 1
            else:
                # Mark as error
                downloader.mark_error(result.doc_id, "Vectorization failed")
                print("FAILED")
                error_count += 1

            # Clean up temp file if not keeping
            if not keep_files and result.local_path.exists():
                result.local_path.unlink()

        # Summary
        print(f"\n=== Pipeline Complete ===")
        print(f"  Vectorized: {success_count}")
        print(f"  Errors: {error_count}")

        # Show final stats
        stats = downloader.get_stats()
        print("\n=== Final Statistics ===")
        for status, count in sorted(stats.items()):
            print(f"  {status}: {count:,}")

        return 0

    finally:
        downloader.disconnect()


def main():
    parser = argparse.ArgumentParser(
        description='SharePoint Document Vectorization Pipeline'
    )
    parser.add_argument(
        '--limit', '-l',
        type=int,
        default=10,
        help='Maximum number of documents to process (default: 10)'
    )
    parser.add_argument(
        '--site', '-s',
        type=str,
        default=None,
        help='Filter by site URL'
    )
    parser.add_argument(
        '--stats',
        action='store_true',
        help='Show statistics only'
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Download only, skip vectorization'
    )
    parser.add_argument(
        '--keep-files',
        action='store_true',
        help='Keep downloaded files after processing'
    )
    parser.add_argument(
        '--reset',
        action='store_true',
        help='Reset processing documents to pending status'
    )

    args = parser.parse_args()

    # Stats only mode
    if args.stats:
        downloader = SharePointDownloader()
        if downloader.connect():
            stats = downloader.get_stats()
            print("\n=== Vectorization Statistics ===")
            total = sum(stats.values())
            for status, count in sorted(stats.items()):
                pct = (count / total * 100) if total > 0 else 0
                print(f"  {status}: {count:,} ({pct:.1f}%)")
            print(f"  Total: {total:,}")

            pending = downloader.get_pending_count(args.site)
            print(f"\n  Pending (target extensions): {pending:,}")
            downloader.disconnect()
        return 0

    # Reset mode
    if args.reset:
        downloader = SharePointDownloader()
        if downloader.connect():
            downloader.reset_processing_status()
            downloader.disconnect()
        return 0

    # Run pipeline
    return run_pipeline(
        limit=args.limit,
        site_url=args.site,
        dry_run=args.dry_run,
        keep_files=args.keep_files
    )


if __name__ == '__main__':
    sys.exit(main())
