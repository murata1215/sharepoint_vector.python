"""
Vectorizer module using OpenAI text-embedding-3-small.
"""
import os
import logging
from dataclasses import dataclass

import numpy as np
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Embedding model configuration
EMBEDDING_MODEL = "text-embedding-3-small"
EMBEDDING_DIMENSIONS = 1536
MAX_TOKENS = 8191  # Max tokens for text-embedding-3-small


@dataclass
class TextChunk:
    """Represents a chunk of text with metadata."""
    text: str
    source_file: str
    sheet_name: str
    chunk_type: str  # "text" or "image_description"
    image_path: str | None = None


def split_text_into_chunks(text: str, max_chars: int = 4000) -> list[str]:
    """
    Split text into chunks that fit within token limits.

    Args:
        text: Text to split
        max_chars: Maximum characters per chunk (rough approximation of tokens)

    Returns:
        List of text chunks
    """
    if len(text) <= max_chars:
        return [text]

    chunks = []
    lines = text.split('\n')
    current_chunk = []
    current_length = 0

    for line in lines:
        line_length = len(line) + 1  # +1 for newline

        if current_length + line_length > max_chars:
            if current_chunk:
                chunks.append('\n'.join(current_chunk))
            current_chunk = [line]
            current_length = line_length
        else:
            current_chunk.append(line)
            current_length += line_length

    if current_chunk:
        chunks.append('\n'.join(current_chunk))

    return chunks


def create_embeddings(texts: list[str], client: OpenAI | None = None) -> list[np.ndarray]:
    """
    Create embeddings for a list of texts.

    Args:
        texts: List of texts to embed
        client: Optional OpenAI client

    Returns:
        List of embedding vectors as numpy arrays
    """
    if client is None:
        client = OpenAI()

    if not texts:
        return []

    # Filter out empty texts
    valid_texts = [t for t in texts if t.strip()]
    if not valid_texts:
        return []

    logger.info(f"Creating embeddings for {len(valid_texts)} texts")

    try:
        response = client.embeddings.create(
            model=EMBEDDING_MODEL,
            input=valid_texts
        )

        embeddings = [np.array(item.embedding) for item in response.data]
        logger.info(f"Successfully created {len(embeddings)} embeddings")

        return embeddings

    except Exception as e:
        logger.error(f"Failed to create embeddings: {e}")
        raise


def create_embedding(text: str, client: OpenAI | None = None) -> np.ndarray:
    """
    Create embedding for a single text.

    Args:
        text: Text to embed
        client: Optional OpenAI client

    Returns:
        Embedding vector as numpy array
    """
    results = create_embeddings([text], client)
    return results[0] if results else np.zeros(EMBEDDING_DIMENSIONS)


def cosine_similarity(vec1: np.ndarray, vec2: np.ndarray) -> float:
    """
    Calculate cosine similarity between two vectors.

    Args:
        vec1: First vector
        vec2: Second vector

    Returns:
        Cosine similarity score (0 to 1)
    """
    dot_product = np.dot(vec1, vec2)
    norm1 = np.linalg.norm(vec1)
    norm2 = np.linalg.norm(vec2)

    if norm1 == 0 or norm2 == 0:
        return 0.0

    return float(dot_product / (norm1 * norm2))


def find_similar(
    query_embedding: np.ndarray,
    embeddings: list[np.ndarray],
    top_k: int = 5
) -> list[tuple[int, float]]:
    """
    Find the most similar embeddings to a query.

    Args:
        query_embedding: Query embedding vector
        embeddings: List of embeddings to search
        top_k: Number of results to return

    Returns:
        List of (index, similarity_score) tuples, sorted by score descending
    """
    if not embeddings:
        return []

    similarities = [
        (i, cosine_similarity(query_embedding, emb))
        for i, emb in enumerate(embeddings)
    ]

    similarities.sort(key=lambda x: x[1], reverse=True)

    return similarities[:top_k]


if __name__ == "__main__":
    # Test embeddings
    test_texts = [
        "次期LF21切替によるデータ抽出バッチのエラー対応",
        "パスワード変更手順マニュアル",
        "データベース接続設定の変更方法",
    ]

    print("Testing vectorizer...")

    try:
        embeddings = create_embeddings(test_texts)

        print(f"\nCreated {len(embeddings)} embeddings")
        print(f"Embedding dimension: {len(embeddings[0])}")

        # Test similarity
        query = "LF21のパスワードを変更する方法"
        query_emb = create_embedding(query)

        print(f"\nQuery: {query}")
        print("Similarities:")

        for i, emb in enumerate(embeddings):
            sim = cosine_similarity(query_emb, emb)
            print(f"  [{i}] {test_texts[i][:40]}... -> {sim:.4f}")

    except Exception as e:
        print(f"Error: {e}")
        print("Make sure OPENAI_API_KEY is set in environment variables or .env file")
