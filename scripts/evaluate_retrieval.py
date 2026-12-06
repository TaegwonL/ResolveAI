import argparse
import json
import math
from pathlib import Path
from statistics import mean, median
from tempfile import TemporaryDirectory
from time import perf_counter

from sqlalchemy.orm import Session

from app.database import DEFAULT_DATABASE_PATH, initialize_database, make_engine
from app.knowledge_documents import ChunkSettings, KnowledgeError, active_documents
from app.knowledge_schemas import RetrievalMethod, RetrievalOptions
from app.retrieval import KnowledgeService, candidates_for
from scripts.seed_knowledge import index_active, seed_knowledge


DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "evaluation"


def load_cases(split: str) -> list[tuple[str, str, set[str]]]:
    questions = json.loads((DATA_DIR / "retrieval_questions.json").read_text(encoding="utf-8"))
    labels = json.loads((DATA_DIR / "retrieval_labels.json").read_text(encoding="utf-8"))
    if questions["version"] != labels["version"] or questions[split].keys() != labels[split].keys():
        raise ValueError("Question and answer key versions or IDs do not match")
    return [(key, query, set(labels[split][key])) for key, query in questions[split].items()]


def valid_source(evidence, candidate) -> bool:
    if candidate is None:
        return False
    chunk, document = candidate.chunk, candidate.document
    return (evidence.document_id == document.document_id and evidence.version == document.version
            and evidence.title == document.title and evidence.section_id == chunk.section_id
            and evidence.section_heading == chunk.section_heading
            and evidence.excerpt == chunk.excerpt == document.source[chunk.start:chunk.end]
            and any(section["section_id"] == chunk.section_id and evidence.excerpt in section["text"]
                    for section in document.sections))


def score(service: KnowledgeService, method: RetrievalMethod, candidates, cases) -> dict:
    by_chunk = {candidate.chunk.chunk_id: candidate for candidate in candidates}
    valid_sections = {f"{candidate.document.document_id}/{candidate.chunk.section_id}" for candidate in candidates}
    metrics = {key: [] for key in ("hit_rate_at_1", "hit_rate_at_3", "recall_at_5", "mrr_at_5", "precision_at_5")}
    no_answer = []
    latencies = []
    results_valid = []
    issues = {}
    options = RetrievalOptions(method=method, top_k=5)
    for key, query, labels in cases:
        if not labels.issubset(valid_sections):
            raise ValueError(f"Unknown or inactive gold sources for {key}")
        result = service.search(query, options, candidates)
        latencies.append(result.retrieval_time_ms)
        returned = []
        for evidence in result.results:
            results_valid.append(valid_source(evidence, by_chunk.get(evidence.chunk_id)))
            returned.append(f"{evidence.document_id}/{evidence.section_id}")
        if not labels:
            no_answer.append(result.insufficient_evidence and not returned)
            if returned:
                issues[key] = {"type": "unanswerable_with_results", "returned": returned}
            continue

        matched = [index for index, retrieved in enumerate(returned, 1) if retrieved in labels]
        metrics["hit_rate_at_1"].append(any(index <= 1 for index in matched))
        metrics["hit_rate_at_3"].append(any(index <= 3 for index in matched))
        metrics["recall_at_5"].append(len(matched) / len(labels))
        metrics["mrr_at_5"].append(1 / matched[0] if matched else 0)
        metrics["precision_at_5"].append(len(matched) / 5)
        if len(matched) < len(labels):
            issues[key] = {"type": "missing_gold", "missing": sorted(labels.difference(returned)), "returned": returned}

    ordered = sorted(latencies)
    return {"evaluation_status": "Evaluated", "answerable": len(cases) - len(no_answer), "unanswerable": len(no_answer),
            **{name: mean(values) if values else None for name, values in metrics.items()},
            "no_answer_detection": mean(no_answer) if no_answer else None,
            "incorrect_retrieval_rate": 1 - mean(no_answer) if no_answer else None,
            "source_validity": mean(results_valid) if results_valid else None,
            "valid_sources": sum(results_valid), "returned_sources": len(results_valid),
            "mean_latency_ms": mean(latencies), "median_latency_ms": median(latencies),
            "p95_latency_ms": ordered[math.ceil(0.95 * len(ordered)) - 1], "issues": issues}


def evaluate(split: str) -> dict:
    root = DEFAULT_DATABASE_PATH.parent
    root.mkdir(parents=True, exist_ok=True)
    cases = load_cases(split)
    with TemporaryDirectory(prefix="retrieval-eval-", dir=root) as temp:
        path = Path(temp)
        engine = make_engine(path / "knowledge.sqlite3")
        service = KnowledgeService(path / "chroma", settings=ChunkSettings())
        try:
            initialize_database(engine)
            started = perf_counter()
            registered = seed_knowledge(engine, service.chunks)
            keyword_index_ms = (perf_counter() - started) * 1000
            with Session(engine, expire_on_commit=False) as session:
                active = active_documents(session)
                candidates = candidates_for(session, active)
            keyword = score(service, RetrievalMethod.KEYWORD, candidates, cases)
            keyword.update(index_time_ms=keyword_index_ms, indexed_documents=len(active), indexed_chunks=len(candidates))
            try:
                if not service.provider.available() or service.provider.kind != "LOCAL_MODEL":
                    raise KnowledgeError(503, "Verified local model files are unavailable")
                vector_index = index_active(engine, service)
                with Session(engine, expire_on_commit=False) as session:
                    indexed_candidates = candidates_for(session, active_documents(session))
                semantic = score(service, RetrievalMethod.SEMANTIC, indexed_candidates, cases)
                semantic.update(vector_index, model=service.provider.name)
            except KnowledgeError as error:
                semantic = {"evaluation_status": "Not Evaluated", "reason": str(error)}
            return {"split": split, "questions": len(cases), "registered_documents": registered,
                    "keyword_minimum_score": service.keyword_minimum, "semantic_minimum_similarity": service.semantic_minimum,
                    "keyword": keyword, "semantic": semantic}
        finally:
            service.vector.close()
            engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate keyword and local semantic retrieval on synthetic policy questions")
    parser.add_argument("--split", choices=("development", "holdout"), default="holdout")
    args = parser.parse_args()
    print(json.dumps(evaluate(args.split), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
