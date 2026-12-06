import json

import httpx
import pytest
from sqlalchemy.orm import Session

from app.classifiers import ClassificationError
from app.database import initialize_database, make_engine
from app.knowledge_documents import active_documents
from app.knowledge_schemas import RetrievalMethod
from app.llm_provider import ChatCompletionsProvider
from app.retrieval import KnowledgeService, candidates_for
from scripts.evaluate_responses import MeteredProvider, assess, load_cases
from scripts.live_evaluation import ENDPOINT, MAX_OUTPUT, MODEL, LiveAuditTransport, write_blind_review
from scripts.seed_knowledge import seed_knowledge


def client_pair(tmp_path, mock, **options):
    audit = LiveAuditTransport(tmp_path, upstream=httpx.MockTransport(mock), **options)
    adapter = ChatCompletionsProvider(ENDPOINT, "mock-secret-from-environment", MODEL,
                                      transport=audit, max_retries=0)
    return MeteredProvider(adapter, audit), audit


def records(folder):
    return [json.loads(line) for line in (folder / "records.jsonl").read_text(encoding="utf-8").splitlines()]


def test_unreported_usage_is_reserved_and_budget_stops_before_send(tmp_path):
    seen = []

    def mock(request):
        seen.append(request)
        return httpx.Response(200, json={"model": MODEL, "choices": [{"finish_reason": "length"}]})

    provider, audit = client_pair(tmp_path, mock, ceiling_usd=0.004)
    args = {"instructions": "Synthetic test", "material": {}, "schema": {}, "schema_name": "test"}
    with pytest.raises(ClassificationError, match="incomplete"):
        provider.structured(**args)
    with pytest.raises(ClassificationError, match="budget limit"):
        provider.structured(**args)
    assert len(seen) == 1
    assert json.loads(seen[0].content)["max_completion_tokens"] == MAX_OUTPUT
    assert audit.measure(0)["calls_without_reported_usage"] == 1
    assert audit.measure(0)["estimated_usd_including_unreported_reservations"] > 0
    assert [event["event"] for event in records(tmp_path)] == ["attempt_reserved", "attempt_result", "stopped"]
    assert provider.adapter.key not in (tmp_path / "records.jsonl").read_text(encoding="utf-8")


def test_access_failure_stops_with_single_attempt_and_excludes_raw_error(tmp_path):
    provider, audit = client_pair(tmp_path, lambda _: httpx.Response(
        401, json={"error": {"code": "invalid_api_key", "message": "mock-secret-from-environment"}}))
    args = {"instructions": "Synthetic test", "material": {}, "schema": {}, "schema_name": "test"}
    with pytest.raises(ClassificationError, match="rejected"):
        provider.structured(**args)
    with pytest.raises(ClassificationError, match="stopped"):
        provider.structured(**args)
    assert audit.measure(0)["calls"] == 1
    assert records(tmp_path)[1]["provider_error_code"] == "invalid_api_key"
    assert "mock-secret" not in (tmp_path / "records.jsonl").read_text(encoding="utf-8")


def test_mock_drafts_preserve_source_and_export_blind_review(tmp_path):
    def mock(request):
        payload = json.loads(request.content)
        material = json.loads(payload["messages"][1]["content"])
        assert "expected_points" not in material
        if "evidence" in material:
            answer = {"excerpts": [{"chunk_id": item["chunk_id"], "exact_excerpt": item["excerpt"]}
                                   for item in material["evidence"]]}
        else:
            answer = {"response_text": "Please confirm the applicable policy.", "abstains": True,
                      "requires_human_review": True, "escalation_required": False}
        return httpx.Response(200, json={"model": MODEL, "usage": {"prompt_tokens": 100, "completion_tokens": 20},
                                        "choices": [{"finish_reason": "stop",
                                                     "message": {"content": json.dumps(answer)}}]})

    provider, audit = client_pair(tmp_path, mock)
    engine = make_engine(tmp_path / "eval.sqlite3")
    service = KnowledgeService(tmp_path / "vectors")
    try:
        initialize_database(engine)
        seed_knowledge(engine, service.chunks)
        with Session(engine) as session:
            candidates = candidates_for(session, active_documents(session))
        first = load_cases("holdout")[:1]
        direct = assess(first, service, candidates, provider=provider)
        keyword = assess(first, service, candidates, RetrievalMethod.KEYWORD, provider=provider)
    finally:
        service.vector.close()
        engine.dispose()
    assert audit.measure(0)["input_tokens"] == 200
    assert direct["exact_source_validity"] is None
    assert direct["source_coverage"] is None and direct["expected_sources"] is None
    assert all(not issue.get("missing_sources") for issue in direct["issues"])
    assert keyword["exact_source_validity"] == 1
    assert keyword["successful_provider_cases"] == 1
    assert all("30 calendar days" in row["reference_policies"][0] for row in provider.review_rows)

    write_blind_review(tmp_path, provider.review_rows)
    review = (tmp_path / "blind_review.md").read_text(encoding="utf-8")
    condition_key = json.loads((tmp_path / "private_condition_key.json").read_text(encoding="utf-8"))
    assert "draft-01" not in review and "llm_only" not in review and "keyword" not in review
    assert {"llm_only", "keyword"} == {value["condition"] for value in condition_key.values()}
    assert all(marker in review for marker in ("R-001", "R-002", "Original supporting policies", "Unsupported claims:"))
