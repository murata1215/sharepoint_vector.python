"""
CLI search interface for document vector search.
"""
import argparse
import logging
from pathlib import Path

from database import VectorDatabase
from vectorizer import create_embedding

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def search_documents(
    query: str,
    db_path: str = "./data/documents.db",
    top_k: int = 5
) -> list[dict]:
    """
    Search for documents matching the query.

    Args:
        query: Natural language search query
        db_path: Path to the database
        top_k: Number of results to return

    Returns:
        List of search result dictionaries
    """
    db = VectorDatabase(db_path)

    # Create embedding for the query
    logger.info(f"Creating embedding for query: {query}")
    query_embedding = create_embedding(query)

    # Search the database
    results = db.search(query_embedding, top_k=top_k)

    # Format results
    formatted_results = []
    for doc, score in results:
        result = {
            "file_path": doc.file_path,
            "sheet_name": doc.sheet_name,
            "content_type": doc.content_type,
            "content": doc.content,
            "image_path": doc.image_path,
            "similarity_score": score
        }
        formatted_results.append(result)

    return formatted_results


def print_results(results: list[dict], show_full_content: bool = False):
    """
    Print search results in a formatted way.

    Args:
        results: List of search result dictionaries
        show_full_content: Whether to show full content or truncate
    """
    if not results:
        print("検索結果が見つかりませんでした。")
        return

    print(f"\n{'='*80}")
    print(f"検索結果: {len(results)} 件")
    print(f"{'='*80}")

    for i, result in enumerate(results, 1):
        print(f"\n[{i}] スコア: {result['similarity_score']:.4f}")
        print(f"    ファイル: {Path(result['file_path']).name}")
        print(f"    シート: {result['sheet_name']}")
        print(f"    種類: {'テキスト' if result['content_type'] == 'text' else '画像説明'}")

        if result['image_path']:
            print(f"    画像: {result['image_path']}")

        content = result['content']
        if not show_full_content and len(content) > 200:
            content = content[:200] + "..."

        print(f"    内容:")
        # Indent content for readability
        for line in content.split('\n'):
            print(f"      {line}")

    print(f"\n{'='*80}")


def interactive_search(db_path: str = "./data/documents.db"):
    """
    Run an interactive search session.

    Args:
        db_path: Path to the database
    """
    print("\n" + "="*60)
    print("ドキュメント検索システム")
    print("="*60)
    print("自然言語でクエリを入力してください。")
    print("終了するには 'q' または 'quit' を入力してください。")
    print("="*60 + "\n")

    while True:
        try:
            query = input("検索クエリ> ").strip()

            if not query:
                continue

            if query.lower() in ('q', 'quit', 'exit'):
                print("終了します。")
                break

            # Check for commands
            if query.startswith('/'):
                handle_command(query, db_path)
                continue

            # Perform search
            results = search_documents(query, db_path)
            print_results(results)

        except KeyboardInterrupt:
            print("\n終了します。")
            break
        except Exception as e:
            logger.error(f"検索エラー: {e}")
            print(f"エラーが発生しました: {e}")


def handle_command(command: str, db_path: str):
    """
    Handle special commands.

    Args:
        command: The command string (starting with /)
        db_path: Path to the database
    """
    cmd = command.lower().strip()

    if cmd == '/stats':
        db = VectorDatabase(db_path)
        stats = db.get_stats()
        print("\nデータベース統計:")
        print(f"  総ドキュメント数: {stats['total_documents']}")
        print(f"  テキスト: {stats['text_documents']}")
        print(f"  画像説明: {stats['image_descriptions']}")
        print(f"  ファイル数: {stats['unique_files']}")

    elif cmd == '/help':
        print("\n利用可能なコマンド:")
        print("  /stats  - データベース統計を表示")
        print("  /help   - このヘルプを表示")
        print("  q/quit  - 終了")

    else:
        print(f"不明なコマンド: {command}")
        print("/help でコマンド一覧を表示できます。")


def main():
    """Main entry point for CLI search."""
    parser = argparse.ArgumentParser(
        description="ドキュメントベクトル検索CLI"
    )
    parser.add_argument(
        "-q", "--query",
        help="検索クエリ（省略時は対話モード）"
    )
    parser.add_argument(
        "-n", "--top-k",
        type=int,
        default=5,
        help="表示する結果の数（デフォルト: 5）"
    )
    parser.add_argument(
        "-d", "--database",
        default="./data/documents.db",
        help="データベースのパス（デフォルト: ./data/documents.db）"
    )
    parser.add_argument(
        "-f", "--full",
        action="store_true",
        help="結果の全文を表示"
    )
    parser.add_argument(
        "-i", "--interactive",
        action="store_true",
        help="対話モードで起動"
    )

    args = parser.parse_args()

    if args.query:
        # Single query mode
        results = search_documents(args.query, args.database, args.top_k)
        print_results(results, show_full_content=args.full)
    else:
        # Interactive mode
        interactive_search(args.database)


if __name__ == "__main__":
    main()
