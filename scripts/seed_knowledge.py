import argparse
import json
import os
from pathlib import Path
from time import perf_counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import initialize_database, make_engine, write_transaction
from app.knowledge_documents import ChunkSettings, active_documents, digest, normalize_source, register_document
from app.knowledge_schemas import DocumentCreate
from app.models import KnowledgeDocument
from app.retrieval import KnowledgeService


CORPUS_DIR = Path(__file__).resolve().parents[1] / "data" / "knowledge"


def seed_knowledge(engine, settings: ChunkSettings) -> int:
    manifest = json.loads((CORPUS_DIR / "manifest.json").read_text(encoding="utf-8"))
    created = 0
    with Session(engine, expire_on_commit=False) as session, write_transaction(session):
        for document_id, title, category, status in manifest["documents"]:
            filename = f"{document_id}.md"
            path = (CORPUS_DIR / filename).resolve()
            if path.parent != CORPUS_DIR:
                raise ValueError("The corpus manifest references a file outside the knowledge folder")
            data = DocumentCreate.model_validate({"document_id": document_id, "title": title, "category": category,
                                                  "status": status, "effective_date": manifest["effective_date"],
                                                  "version": manifest["version"],
                                                  "filename": filename, "content": path.read_text(encoding="utf-8")})
            existing = session.scalar(select(KnowledgeDocument).where(KnowledgeDocument.document_id == document_id,
                                                                      KnowledgeDocument.version == data.version))
            if existing is not None:
                if existing.content_hash != digest(normalize_source(filename, data.content).strip()):
                    raise ValueError(f"Seed content changed for {document_id}. Register a newer version.")
            else:
                register_document(session, data, settings)
                created += 1
    return created


def index_active(engine, service: KnowledgeService) -> dict:
    with Session(engine) as reader:
        documents = [(row.document_id, row.version) for row in active_documents(reader)]
    count = 0
    started = perf_counter()
    for document_id, version in documents:
        with Session(engine, expire_on_commit=False) as session:
            count += service.index(session, document_id, version).chunk_count
    return {"indexed_documents": len(documents), "indexed_chunks": count, "index_time_ms": (perf_counter() - started) * 1000}


def main() -> None:
    parser = argparse.ArgumentParser(description="Register the synthetic Harbor Finch Commerce knowledge base")
    parser.add_argument("--index", action="store_true", help="Index current documents with the prepared local model")
    args = parser.parse_args()
    engine = make_engine()
    service = KnowledgeService(Path(os.getenv("RESOLVEAI_CHROMA_PATH") or f"{engine.url.database}.vectors"))
    try:
        initialize_database(engine)
        summary = {"registered_documents": seed_knowledge(engine, service.chunks)}
        if args.index:
            summary.update(index_active(engine, service))
        print(json.dumps(summary))
    finally:
        service.vector.close()
        engine.dispose()


if __name__ == "__main__":
    main()
