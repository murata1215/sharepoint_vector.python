#!/usr/bin/env python3
"""
SharePoint Downloader - Main entry point

Downloads documents from SharePoint based on database records.
Documents with vector_status='pending' will be downloaded to temp directory.

Usage:
    python main.py                    # Download 10 pending documents
    python main.py --limit 50         # Download 50 documents
    python main.py --stats            # Show vectorization statistics
    python main.py --reset            # Reset 'processing' status to 'pending'
"""
import argparse
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.downloader import SharePointDownloader


def main():
    parser = argparse.ArgumentParser(
        description='Download pending documents from SharePoint'
    )
    parser.add_argument(
        '--limit', '-l',
        type=int,
        default=10,
        help='Maximum number of documents to download (default: 10)'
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
        help='Show vectorization statistics only'
    )
    parser.add_argument(
        '--reset',
        action='store_true',
        help='Reset processing documents to pending'
    )
    parser.add_argument(
        '--no-clean',
        action='store_true',
        help='Do not clean temp directory before downloading'
    )

    args = parser.parse_args()

    downloader = SharePointDownloader()

    if not downloader.connect():
        print("Failed to connect to database")
        return 1

    try:
        if args.stats:
            # Show statistics
            stats = downloader.get_stats()
            print("\n=== Vectorization Statistics ===")
            total = sum(stats.values())
            for status, count in sorted(stats.items()):
                pct = (count / total * 100) if total > 0 else 0
                print(f"  {status}: {count:,} ({pct:.1f}%)")
            print(f"  Total: {total:,}")

            # Show pending count for target extensions
            pending = downloader.get_pending_count(args.site)
            print(f"\n  Pending (target extensions only): {pending:,}")
            return 0

        if args.reset:
            # Reset processing status
            downloader.reset_processing_status()
            return 0

        # Download pending documents
        print(f"\n=== Downloading Pending Documents ===")
        print(f"Limit: {args.limit}")
        if args.site:
            print(f"Site filter: {args.site}")
        print()

        results = downloader.download_pending(
            limit=args.limit,
            site_url=args.site,
            clean_temp=not args.no_clean
        )

        # Show results
        if results:
            print("\n=== Downloaded Files ===")
            for r in results:
                status = "OK" if r.success else f"FAILED: {r.error_message}"
                path = r.local_path or "N/A"
                print(f"  [{r.doc_id}] {r.file_name}: {status}")
                if r.success:
                    print(f"       -> {path}")

        return 0

    finally:
        downloader.disconnect()


if __name__ == '__main__':
    sys.exit(main())
