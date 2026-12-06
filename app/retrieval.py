import os
import re
from collections import Counter
from dataclasses import dataclass
from math import log
from pathlib import Path
from time import perf_counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.knowledge_documents import ChunkSettings, KnowledgeError, document_revision, find_document
from app.knowledge_schemas import Evidence, RetrievalMethod, RetrievalOptions, SearchResult
from app.knowledge_vectors import ChromaStore, EmbeddingProvider, LocalMiniLM
from app.database import write_transaction
from app.models import Category, DocumentStatus, IndexStatus, KnowledgeChunk, KnowledgeDocument


STOP_WORDS = frozenset("a an and are as at be been but by can could did do does for from had has have how i if in is it "
                       "its me my of on or our please should so that the their them then there these they this those to "
                       "us was we were what when where which who will with would you your support policy guide help "
                       "company customer current find need want about get use tell know still policy policies".split())


def tokens(value: str) -> list[str]:
    return [word for word in re.findall(r"[a-z0-9]+", value.lower()) if len(word) > 1 and word not in STOP_WORDS]


@dataclass(frozen=True)
class Candidate:
    chunk: KnowledgeChunk
    document: KnowledgeDocument

    def embedding_text(self) -> str:
        return f"{self.document.title}\n{self.chunk.section_heading}\n{self.chunk.excerpt}"

    def metadata(self) -> dict:
        return {"document_id": self.document.document_id, "title": self.document.title,
                "version": self.document.version, "category": self.document.category.value,
                "effective_date": self.document.effective_date.isoformat(), "section_id": self.chunk.section_id,
                "section_heading": self.chunk.section_heading, "content_hash": self.chunk.content_hash}


def candidates_for(session: Session, documents: list[KnowledgeDocument]) -> list[Candidate]:
    if not documents:
        return []
    by_id = {doc.id: doc for doc in documents}
    chunks = session.scalars(select(KnowledgeChunk).where(KnowledgeChunk.document_pk.in_(by_id))
                             .order_by(KnowledgeChunk.document_pk, KnowledgeChunk.start, KnowledgeChunk.chunk_id))
    candidates = [Candidate(chunk, by_id[chunk.document_pk]) for chunk in chunks]
    counts = Counter(candidate.chunk.document_pk for candidate in candidates)
    if any(counts[row.id] != row.chunk_count for row in documents):
        raise KnowledgeError(503, "Stored source chunks are inconsistent. Check the knowledge database.")
    return candidates


def metadata_for(candidates: list[Candidate]) -> dict[str, dict]:
    return {candidate.chunk.chunk_id: candidate.metadata() for candidate in candidates}


def keyword_scores(query: str, candidates: list[Candidate], minimum: float) -> list[tuple[Candidate, float]]:
    terms = sorted(set(tokens(query)))
    if not terms or not candidates:
        return []
    documents = [Counter(tokens(candidate.embedding_text())) for candidate in candidates]
    # IDF is compressed in very small or explicitly filtered corpora.
    threshold = minimum * min(1, len(documents) / 3)
    mean_length = max(1, sum(sum(doc.values()) for doc in documents) / len(documents))
    inverse = {}
    for term in terms:
        frequency = sum(term in doc for doc in documents)
        inverse[term] = log(1 + (len(documents) - frequency + 0.5) / (frequency + 0.5))
    scores = []
    for candidate, frequencies in zip(candidates, documents, strict=True):
        hits = [term for term in terms if frequencies[term]]
        if len(hits) < min(2, len(terms)):
            continue
        length_factor = 1.5 * (0.25 + 0.75 * sum(frequencies.values()) / mean_length)
        score = sum(inverse[term] * 2.5 * frequencies[term] / (frequencies[term] + length_factor) for term in hits)
        if score >= threshold:
            scores.append((candidate, score))
    return scores


class KnowledgeService:
    def __init__(self, vector_path: Path, provider: EmbeddingProvider | None = None,
                 settings: ChunkSettings | None = None, keyword_minimum: float | None = None,
                 semantic_minimum: float | None = None):
        self.provider = provider if provider is not None else LocalMiniLM()
        self.vector = ChromaStore(vector_path, self.provider)
        self.chunks = settings or ChunkSettings.from_env()
        self.keyword_minimum = (float(os.getenv("RESOLVEAI_KEYWORD_MIN_SCORE", "1.6"))
                                if keyword_minimum is None else keyword_minimum)
        self.semantic_minimum = (float(os.getenv("RESOLVEAI_SEMANTIC_MIN_SIMILARITY", "0.48"))
                                 if semantic_minimum is None else semantic_minimum)
        if not 0 <= self.keyword_minimum <= 100 or not 0 <= self.semantic_minimum <= 1:
            raise ValueError("Invalid retrieval thresholds")

    def index(self, session: Session, document_id: str, version: int | None = None) -> KnowledgeDocument:
        with self.vector.lock:
            with session.begin():
                row = find_document(session, document_id, version)
                version = row.version
                if row.status == DocumentStatus.INACTIVE:
                    raise KnowledgeError(409, "Inactive documents are excluded from indexing")
                candidates = candidates_for(session, [row])
                metadata = metadata_for(candidates)
            try:
                if not self.provider.available():
                    raise KnowledgeError(503, "Embedding model unavailable. Prepare the local MiniLM model first.")
                if len(candidates) != row.chunk_count:
                    raise KnowledgeError(503, "Indexing failed because the source chunk count is inconsistent")
                if (row.index_status != IndexStatus.INDEXED or row.indexed_model != self.provider.name
                        or not self.vector.matching_metadata(metadata)):
                    self.vector.upsert(metadata, [candidate.embedding_text() for candidate in candidates])
                    if not self.vector.matching_metadata(metadata):
                        raise KnowledgeError(503, "Indexing failed verification. Retry indexing to repair it.")
            except KnowledgeError:
                with write_transaction(session):
                    session.refresh(row)
                    row.index_status = IndexStatus.FAILED
                    row.indexed_model = None
                raise
            with write_transaction(session):
                session.refresh(row)
                row.index_status = IndexStatus.INDEXED
                row.indexed_model = self.provider.name
            return row

    def consistent(self, row: KnowledgeDocument, candidates: list[Candidate]) -> bool:
        return (row.index_status == IndexStatus.INDEXED and row.indexed_model == self.provider.name
                and len(candidates) == row.chunk_count and self.vector.matching_metadata(metadata_for(candidates)))

    def search(self, query: str, options: RetrievalOptions, candidates: list[Candidate],
               category_hint: Category | None = None, review: bool = False) -> SearchResult:
        started = perf_counter()
        allowed = [candidate for candidate in candidates
                   if (options.document_id is None or candidate.document.document_id == options.document_id)
                   and (options.category is None or candidate.document.category == options.category)]
        if options.method == RetrievalMethod.KEYWORD:
            scores = keyword_scores(query, allowed, self.keyword_minimum)
            ranked = sorted(scores, key=lambda row: (-row[1], row[0].document.category != category_hint,
                                                      row[0].chunk.chunk_id))
        else:
            ranked = self.semantic(query, allowed, options.top_k, category_hint)

        seen = set()
        selected = []
        for candidate, score in ranked:
            section = (candidate.document.id, candidate.chunk.section_id)
            if section in seen:
                continue
            seen.add(section)
            selected.append((candidate, score))
            if len(selected) == options.top_k:
                break
        elapsed = (perf_counter() - started) * 1000
        results = [Evidence(document_id=c.document.document_id, title=c.document.title, version=c.document.version,
                            section_id=c.chunk.section_id, section_heading=c.chunk.section_heading,
                            chunk_id=c.chunk.chunk_id, excerpt=c.chunk.excerpt, method=options.method, rank=rank,
                            raw_score=score, retrieval_time_ms=elapsed)
                   for rank, (c, score) in enumerate(selected, 1)]
        return SearchResult(method=options.method, insufficient_evidence=not results, results=results,
                            retrieval_time_ms=elapsed, requires_human_review=review)

    def semantic(self, query: str, candidates: list[Candidate], top_k: int,
                 category_hint: Category | None) -> list[tuple[Candidate, float]]:
        if not self.provider.available():
            raise KnowledgeError(503, "Embedding model unavailable. Prepare the local MiniLM model first.")
        if not candidates:
            return []
        by_document = {}
        for candidate in candidates:
            by_document.setdefault(candidate.document.id, []).append(candidate)
        if any(not self.consistent(group[0].document, group) for group in by_document.values()):
            raise KnowledgeError(503, "Semantic index is incomplete or out of sync. Index the active documents again.")

        by_id = {candidate.chunk.chunk_id: candidate for candidate in candidates}
        ranked = self.vector.nearest(query, list(by_id), top_k * 4)
        accepted = [(by_id[key], score) for key, score in ranked if key in by_id and 1 - score >= self.semantic_minimum]
        return sorted(accepted, key=lambda row: (row[1], row[0].document.category != category_hint, row[0].chunk.chunk_id))
