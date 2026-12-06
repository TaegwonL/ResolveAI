import math
import os
from pathlib import Path
from threading import RLock
from typing import Protocol

from app.knowledge_documents import KnowledgeError, digest


MODEL_NAME = "all-MiniLM-L6-v2"
MODEL_SHA256 = "913d7300ceae3b2dbc2c50d1de4baacab4be7b9380491c27fab7418616a16ec3"
MODEL_CACHE = Path(__file__).resolve().parents[1] / "data" / "local" / "models" / MODEL_NAME
MODEL_FILES = ("config.json", "model.onnx", "special_tokens_map.json", "tokenizer_config.json", "tokenizer.json", "vocab.txt")


class EmbeddingProvider(Protocol):
    name: str
    kind: str

    def available(self) -> bool: ...
    def embed(self, texts: list[str]) -> list[list[float]]: ...


class LocalMiniLM:
    name = f"{MODEL_NAME}-onnx-{MODEL_SHA256[:12]}"
    kind = "LOCAL_MODEL"

    def __init__(self, path: Path | None = None):
        self.path = path or Path(os.getenv("RESOLVEAI_MODEL_DIR") or MODEL_CACHE)
        self.encoder = None
        self.lock = RLock()

    def available(self) -> bool:
        return all((self.path / "onnx" / filename).is_file() for filename in MODEL_FILES)

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not self.available():
            raise KnowledgeError(503, "Embedding model unavailable. Prepare the local MiniLM model first.")
        with self.lock:
            try:
                if self.encoder is None:
                    from chromadb.utils.embedding_functions.onnx_mini_lm_l6_v2 import ONNXMiniLM_L6_V2

                    class OfflineMiniLM(ONNXMiniLM_L6_V2):
                        def _download_model_if_not_exists(self):
                            # File presence is checked above. Never delegate to the downloader.
                            return None

                    self.encoder = OfflineMiniLM(preferred_providers=["CPUExecutionProvider"])
                    self.encoder.DOWNLOAD_PATH = self.path
                return [vector.tolist() for vector in self.encoder(texts)]
            except Exception:
                raise KnowledgeError(503, "Embedding model unavailable or could not encode input") from None


class ChromaStore:
    def __init__(self, path: Path, provider: EmbeddingProvider):
        self.path = path.resolve()
        self.provider = provider
        self.lock = RLock()
        self.client = None
        self.collection = None

    def open(self):
        if self.collection is None:
            try:
                from chromadb import PersistentClient
                from chromadb.config import Settings

                if self.client is None:
                    self.path.parent.mkdir(parents=True, exist_ok=True)
                    self.client = PersistentClient(path=str(self.path), settings=Settings(
                        anonymized_telemetry=False, chroma_otel_collection_endpoint="", chroma_otel_granularity="none",
                    ))
                name = f"resolveai-{digest(self.provider.name)[:20]}"
                self.collection = self.client.get_or_create_collection(
                    name=name, configuration={"hnsw": {"space": "cosine"}}, embedding_function=None,
                )
            except Exception:
                raise KnowledgeError(503, "ChromaDB unavailable. Check the local vector store.") from None
        return self.collection

    def close(self):
        with self.lock:
            if self.client is not None:
                self.client.close()
                self.client = self.collection = None

    def health(self) -> bool:
        with self.lock:
            try:
                self.open().count()
                return True
            except Exception:
                return False

    def matching_metadata(self, expected: dict[str, dict]) -> bool:
        with self.lock:
            collection = self.open()
            try:
                ids = list(expected)
                for start in range(0, len(ids), 256):
                    batch = ids[start:start + 256]
                    stored = collection.get(ids=batch, include=["metadatas"])
                    actual = dict(zip(stored["ids"], stored["metadatas"], strict=True))
                    if any(actual.get(key) != expected[key] for key in batch):
                        return False
                return True
            except Exception:
                raise KnowledgeError(503, "ChromaDB unavailable while verifying the index") from None

    def upsert(self, metadata: dict[str, dict], texts: list[str]):
        with self.lock:
            collection = self.open()
            ids = list(metadata)
            for start in range(0, len(ids), 64):
                batch = ids[start:start + 64]
                vectors = self.provider.embed(texts[start:start + 64])
                try:
                    collection.upsert(ids=batch, embeddings=vectors, metadatas=[metadata[key] for key in batch])
                except Exception:
                    raise KnowledgeError(503, "Indexing failed while writing to ChromaDB. Retry indexing.") from None

    def nearest(self, text: str, ids: list[str], count: int) -> list[tuple[str, float]]:
        with self.lock:
            collection = self.open()
            query = self.provider.embed([text])
            try:
                response = collection.query(ids=ids, query_embeddings=query, n_results=min(count, len(ids)),
                                            include=["distances"])
                found = zip(response["ids"][0], response["distances"][0], strict=True)
                return [(key, score) for key, score in found if math.isfinite(score)]
            except Exception:
                raise KnowledgeError(503, "ChromaDB unavailable while searching the index") from None
