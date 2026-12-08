"""Retrieval over saved lesson transcripts with ChromaDB.

Transcripts saved by get_transcript.py (transcripts/<video_id>.txt) are split
into chunks, embedded with ChromaDB's default embedding function and stored in
a local collection. `retrieve()` returns the most relevant chunks for a
question, ready to be passed to the LLM as context.
"""
import os
from typing import Dict, List, Optional, Tuple

import chromadb

try:
    from backend.config import CHROMA_DIR, TRANSCRIPTS_DIR
except ImportError:  # run as a script from backend/
    from config import CHROMA_DIR, TRANSCRIPTS_DIR

DEFAULT_TRANSCRIPTS_DIR = TRANSCRIPTS_DIR
DEFAULT_DB_DIR = CHROMA_DIR
COLLECTION_NAME = "german_lessons"


def chunk_text(text: str, max_lines: int = 8, overlap: int = 2) -> List[str]:
    """Split a transcript into overlapping chunks of consecutive lines."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        return []
    step = max(1, max_lines - overlap)
    last_start = max(1, len(lines) - overlap)
    return [" ".join(lines[i:i + max_lines]) for i in range(0, last_start, step)]


class TranscriptRAG:
    def __init__(self, db_dir: str = DEFAULT_DB_DIR):
        self.client = chromadb.PersistentClient(path=db_dir)
        self.collection = self.client.get_or_create_collection(COLLECTION_NAME)

    def index_directory(self, directory: str = DEFAULT_TRANSCRIPTS_DIR) -> int:
        """Index every .txt transcript in `directory`. Returns the number of chunks added."""
        if not os.path.isdir(directory):
            return 0
        added = 0
        for filename in sorted(os.listdir(directory)):
            if not filename.endswith(".txt"):
                continue
            with open(os.path.join(directory, filename), "r", encoding="utf-8") as f:
                chunks = chunk_text(f.read())
            if not chunks:
                continue
            source = filename[:-4]
            # upsert keeps re-indexing idempotent
            self.collection.upsert(
                documents=chunks,
                metadatas=[{"source": source, "chunk": i} for i in range(len(chunks))],
                ids=[f"{source}-{i}" for i in range(len(chunks))],
            )
            added += len(chunks)
        return added

    def retrieve(self, question: str, n_results: int = 3) -> List[Dict]:
        """Return the chunks most similar to `question` with their source."""
        if self.collection.count() == 0:
            return []
        res = self.collection.query(
            query_texts=[question],
            n_results=min(n_results, self.collection.count()),
        )
        return [
            {"text": doc, "source": meta.get("source"), "distance": dist}
            for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0])
        ]

    def answer(self, chat, question: str, n_results: int = 3) -> Tuple[Optional[str], List[Dict]]:
        """Retrieve lesson excerpts and let the LLM answer from them.

        `chat` is a backend.chat.MistralChat. Returns (answer, retrieved chunks);
        the answer is None when nothing is indexed or the LLM call failed.
        """
        hits = self.retrieve(question, n_results)
        if not hits:
            return None, []
        return chat.generate_text(build_prompt(question, hits), temperature=0.3), hits


def build_prompt(question: str, contexts: List[Dict]) -> str:
    """Prompt that asks the LLM to answer only from the retrieved lesson excerpts."""
    context_block = "\n\n".join(f"[{c['source']}] {c['text']}" for c in contexts)
    return (
        "You are a German teacher. Answer the question using only the lesson excerpts below. "
        "If they do not contain the answer, say so.\n\n"
        f"Lesson excerpts:\n{context_block}\n\nQuestion: {question}"
    )


if __name__ == "__main__":
    import sys

    rag = TranscriptRAG()
    print(f"Indexed {rag.index_directory()} chunks")
    question: Optional[str] = " ".join(sys.argv[1:]) or "How do I greet someone formally?"
    for hit in rag.retrieve(question):
        print(f"- ({hit['source']}, {hit['distance']:.3f}) {hit['text'][:120]}")
