"""
Main pipeline for document vectorization.

This script orchestrates:
1. Document parsing (Excel, Word, PowerPoint, PDF - text and image extraction)
2. Image analysis using Claude/OpenAI API
3. Text vectorization using OpenAI embeddings
4. Storage in SQLite database
"""
import argparse
import logging
import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent / "src"))

from document_parser import parse_directory, get_supported_extensions
from document_models import ParsedDocument
from image_analyzer import analyze_image
from vectorizer import create_embedding
from database import VectorDatabase

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def process_document(
    document: ParsedDocument,
    db: VectorDatabase,
    analyze_images: bool = True
) -> dict:
    """
    Process a single document (any supported format).

    Args:
        document: Parsed document (Excel, Word, PowerPoint, or PDF)
        db: Vector database instance
        analyze_images: Whether to analyze images with Claude/OpenAI API

    Returns:
        Statistics about the processing
    """
    stats = {
        "file": document.file_path,
        "document_type": document.document_type,
        "sections_processed": 0,
        "text_chunks_added": 0,
        "images_analyzed": 0,
        "deleted_existing": 0,
        "errors": []
    }

    # Delete existing data for this file (avoid duplicates on re-run)
    deleted_count = db.delete_by_file_path(document.file_path)
    if deleted_count > 0:
        stats["deleted_existing"] = deleted_count
        logger.info(f"Deleted {deleted_count} existing records for this file")

    for section in document.sections:
        logger.info(f"Processing section: {section.name}")

        # Process text content
        text_content = section.text_content
        if text_content.strip():
            try:
                # Create embedding for the section text
                embedding = create_embedding(text_content)

                # Add to database
                db.add_document(
                    file_path=document.file_path,
                    sheet_name=section.name,  # Reuse sheet_name column for section name
                    content_type="text",
                    content=text_content,
                    embedding=embedding
                )

                stats["text_chunks_added"] += 1
                logger.info(f"  Added text content ({len(text_content)} chars)")

            except Exception as e:
                error_msg = f"Failed to process text for section {section.name}: {e}"
                logger.error(error_msg)
                stats["errors"].append(error_msg)

        # Process images
        if analyze_images:
            for image_data in section.images:
                try:
                    # Analyze image with Claude/OpenAI
                    analysis = analyze_image(image_data.image_path)

                    # Combine description and extracted text
                    image_content = f"【画像説明】\n{analysis.description}"
                    if analysis.extracted_text:
                        image_content += f"\n\n【抽出テキスト】\n{analysis.extracted_text}"

                    # Create embedding
                    embedding = create_embedding(image_content)

                    # Add to database
                    db.add_document(
                        file_path=document.file_path,
                        sheet_name=section.name,
                        content_type="image_description",
                        content=image_content,
                        embedding=embedding,
                        image_path=image_data.image_path
                    )

                    stats["images_analyzed"] += 1
                    logger.info(f"  Analyzed image: {Path(image_data.image_path).name}")

                except Exception as e:
                    error_msg = f"Failed to analyze image {image_data.image_path}: {e}"
                    logger.error(error_msg)
                    stats["errors"].append(error_msg)

        stats["sections_processed"] += 1

    return stats


def run_pipeline(
    input_dir: str = "./input",
    image_dir: str = "./temp/images",
    db_path: str = "./data/documents.db",
    analyze_images: bool = True,
    clear_db: bool = False
):
    """
    Run the full document vectorization pipeline.

    Args:
        input_dir: Directory containing document files (.xlsx, .docx, .pptx, .pdf)
        image_dir: Directory to store extracted images
        db_path: Path to the SQLite database
        analyze_images: Whether to analyze images with Claude/OpenAI API
        clear_db: Whether to clear the database before processing
    """
    input_path = Path(input_dir)
    image_path = Path(image_dir)

    # Ensure directories exist
    input_path.mkdir(parents=True, exist_ok=True)
    image_path.mkdir(parents=True, exist_ok=True)

    # Initialize database
    db = VectorDatabase(db_path)

    if clear_db:
        logger.info("Clearing existing database...")
        db.clear()

    # Get initial stats
    initial_stats = db.get_stats()
    logger.info(f"Database initial state: {initial_stats}")
    logger.info(f"Supported formats: {get_supported_extensions()}")

    # Process all supported documents
    all_stats = []

    for document in parse_directory(input_path, image_path):
        logger.info(f"\n{'='*60}")
        logger.info(f"Processing: {document.file_path} ({document.document_type})")
        logger.info(f"{'='*60}")

        stats = process_document(document, db, analyze_images)
        all_stats.append(stats)

        logger.info(f"Completed: {stats['text_chunks_added']} text chunks, {stats['images_analyzed']} images")

        if stats["errors"]:
            logger.warning(f"Errors encountered: {len(stats['errors'])}")

    # Final summary
    final_stats = db.get_stats()

    print("\n" + "="*60)
    print("パイプライン完了")
    print("="*60)
    print(f"\n処理したファイル数: {len(all_stats)}")

    total_deleted = sum(s["deleted_existing"] for s in all_stats)
    total_text = sum(s["text_chunks_added"] for s in all_stats)
    total_images = sum(s["images_analyzed"] for s in all_stats)
    total_errors = sum(len(s["errors"]) for s in all_stats)

    if total_deleted > 0:
        print(f"削除した既存レコード: {total_deleted}")
    print(f"追加したテキストチャンク: {total_text}")
    print(f"解析した画像数: {total_images}")
    print(f"エラー数: {total_errors}")

    print(f"\nデータベース統計:")
    print(f"  総ドキュメント数: {final_stats['total_documents']}")
    print(f"  テキスト: {final_stats['text_documents']}")
    print(f"  画像説明: {final_stats['image_descriptions']}")
    print(f"  ファイル数: {final_stats['unique_files']}")

    return all_stats


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="ドキュメントベクトル化パイプライン（Excel, Word, PowerPoint, PDF対応）"
    )
    parser.add_argument(
        "-i", "--input",
        default="./input",
        help="入力ドキュメントのディレクトリ（デフォルト: ./input）"
    )
    parser.add_argument(
        "-t", "--temp",
        default="./temp/images",
        help="画像出力ディレクトリ（デフォルト: ./temp/images）"
    )
    parser.add_argument(
        "-d", "--database",
        default="./data/documents.db",
        help="データベースパス（デフォルト: ./data/documents.db）"
    )
    parser.add_argument(
        "--no-images",
        action="store_true",
        help="画像解析をスキップ"
    )
    parser.add_argument(
        "--clear",
        action="store_true",
        help="処理前にデータベースをクリア"
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="詳細なログ出力"
    )

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    try:
        run_pipeline(
            input_dir=args.input,
            image_dir=args.temp,
            db_path=args.database,
            analyze_images=not args.no_images,
            clear_db=args.clear
        )
    except KeyboardInterrupt:
        print("\n処理が中断されました。")
        sys.exit(1)
    except Exception as e:
        logger.error(f"パイプラインエラー: {e}")
        raise


if __name__ == "__main__":
    main()
