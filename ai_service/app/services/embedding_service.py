import os
import pickle
from pathlib import Path
import numpy as np
import faiss
from sentence_transformers import SentenceTransformer
from loguru import logger
from app.core.config import settings


class EmbeddingService:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        logger.info(f"Loading embedding model: {settings.EMBEDDING_MODEL}")
        self.model = SentenceTransformer(settings.EMBEDDING_MODEL)
        self.dimension = self.model.get_sentence_embedding_dimension()
        self.index = None
        self.chunks = []
        self.chunk_sources = []
        self._initialized = True
        logger.info(f"Embedding model loaded (dim={self.dimension})")

    def _chunk_text(self, text: str, chunk_size: int = 200, overlap: int = 50) -> list[str]:
        words = text.split()
        chunks = []
        start = 0
        while start < len(words):
            end = start + chunk_size
            chunk = " ".join(words[start:end])
            if chunk.strip():
                chunks.append(chunk.strip())
            start += chunk_size - overlap
        return chunks

    def build_index(self):
        data_dir = Path(settings.DATA_DIR)
        index_path = Path(settings.FAISS_INDEX_PATH)

        all_chunks = []
        all_sources = []

        for file_name in ["ideal_answers.txt"]:
            file_path = data_dir / file_name
            if not file_path.exists():
                logger.warning(f"Data file not found: {file_path}")
                continue

            text = file_path.read_text(encoding="utf-8")
            chunks = self._chunk_text(text)
            all_chunks.extend(chunks)
            all_sources.extend([file_name] * len(chunks))
            logger.info(f"Chunked {file_name}: {len(chunks)} chunks")

        if not all_chunks:
            logger.error("No data chunks found — FAISS index will be empty")
            self.index = faiss.IndexFlatL2(self.dimension)
            return

        logger.info(f"Encoding {len(all_chunks)} chunks...")
        embeddings = self.model.encode(all_chunks, show_progress_bar=False, convert_to_numpy=True)
        embeddings = np.array(embeddings).astype("float32")

        self.index = faiss.IndexFlatL2(self.dimension)
        self.index.add(embeddings)
        self.chunks = all_chunks
        self.chunk_sources = all_sources

        index_path.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self.index, str(index_path / "index.faiss"))
        with open(index_path / "metadata.pkl", "wb") as f:
            pickle.dump({"chunks": self.chunks, "sources": self.chunk_sources}, f)

        logger.info(f"FAISS index built: {self.index.ntotal} vectors stored at {index_path}")

    def load_index(self) -> bool:
        index_path = Path(settings.FAISS_INDEX_PATH)
        faiss_file = index_path / "index.faiss"
        meta_file = index_path / "metadata.pkl"

        if faiss_file.exists() and meta_file.exists():
            self.index = faiss.read_index(str(faiss_file))
            with open(meta_file, "rb") as f:
                meta = pickle.load(f)
            self.chunks = meta["chunks"]
            self.chunk_sources = meta["sources"]
            logger.info(f"FAISS index loaded: {self.index.ntotal} vectors")
            return True
        return False

    def ensure_index(self):
        if self.index is not None and self.index.ntotal > 0:
            return
        if not self.load_index():
            logger.info("No existing index found — building from scratch")
            self.build_index()

    def search(self, query: str, top_k: int = 5, distance_threshold: float = 1.5) -> list[dict]:
        self.ensure_index()
        if self.index is None or self.index.ntotal == 0:
            return []

        query_embedding = self.model.encode([query], convert_to_numpy=True).astype("float32")
        distances, indices = self.index.search(query_embedding, min(top_k, self.index.ntotal))

        results = []
        for dist, idx in zip(distances[0], indices[0]):
            if idx < len(self.chunks) and dist <= distance_threshold:
                results.append({
                    "text": self.chunks[idx],
                    "source": self.chunk_sources[idx],
                    "distance": float(dist),
                })
        return results
