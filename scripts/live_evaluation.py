import json
import os
import random
from datetime import UTC, datetime
from html import escape
from pathlib import Path

import httpx

from app.classifiers import ClassificationError


MODEL = "gpt-5.4-mini-2026-03-17"
ENDPOINT = "https://api.openai.com/v1/chat/completions"
MAX_CALLS = 120
MAX_OUTPUT = 512
MAX_BYTES = 12_000
CEILING_USD = 1.50
DEFAULT_RUN = Path(__file__).resolve().parents[1] / ".eval-output" / "phase-5-5-live"
REPORTED_ERROR_CODES = frozenset({
    "insufficient_quota", "invalid_api_key", "model_not_found", "rate_limit_exceeded",
    "unsupported_parameter", "invalid_json_schema",
})


def usage_cost(input_tokens, output_tokens):
    return (3 * input_tokens + 18 * output_tokens) / 4_000_000


def write_json(path, data):
    with path.open("x", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2, allow_nan=False)
        file.write("\n")


class LiveAuditTransport(httpx.BaseTransport):
    """Reserve each attempt on disk before sending a request. Keep unknown usage reserved."""

    def __init__(self, path, *, upstream=None, ceiling_usd=CEILING_USD):
        self.path = path
        self.upstream = upstream
        self.ceiling_usd = ceiling_usd
        self.attempts = []
        self.spending_bound = 0.0
        self.stop_reason = None
        self.context = {}

    def record(self, kind, **data):
        line = json.dumps({"event": kind, "utc": datetime.now(UTC).isoformat(), **self.context, **data},
                          ensure_ascii=False, allow_nan=False)
        with (self.path / "records.jsonl").open("a", encoding="utf-8") as file:
            file.write(line + "\n")
            file.flush()
            os.fsync(file.fileno())

    def stop(self, reason):
        self.stop_reason = reason
        self.record("stopped", reason=reason)

    def handle_request(self, request):
        if self.stop_reason:
            raise ClassificationError("Live evaluation stopped before dispatch", 503)
        content = request.content
        payload = json.loads(content)
        if (request.method != "POST" or str(request.url) != ENDPOINT or payload["model"] != MODEL
                or payload["max_completion_tokens"] != MAX_OUTPUT or len(content) > MAX_BYTES):
            raise ClassificationError("Live evaluation request is outside the approved scope", 422)
        reserve = usage_cost(len(content) + 512, MAX_OUTPUT)
        if len(self.attempts) >= MAX_CALLS or self.spending_bound + reserve > self.ceiling_usd:
            self.stop("Approved request count or estimated spending limit would be exceeded")
            raise ClassificationError("Live evaluation budget limit", 429)

        attempt = len(self.attempts) + 1
        self.record("attempt_reserved", attempt=attempt, request_bytes=len(content), maximum_output_tokens=MAX_OUTPUT,
                    estimated_reserved_usd=reserve)
        self.attempts.append((None, None, reserve))
        self.spending_bound += reserve
        try:
            with (self.upstream or httpx.HTTPTransport(retries=0, trust_env=False)) as transport:
                response = transport.handle_request(request)
                response.read()
        except httpx.TransportError:
            self.record("attempt_result", attempt=attempt, result="transport_error",
                        input_tokens=None, output_tokens=None)
            if attempt == 1:
                self.stop("The first evaluation request could not connect or timed out")
            raise

        try:
            body = response.json()
        except ValueError:
            body = None
        body = body if isinstance(body, dict) else {}
        usage = body.get("usage")
        usage = usage if isinstance(usage, dict) else {}
        input_tokens, output_tokens = (usage.get(name) for name in ("prompt_tokens", "completion_tokens"))
        known = all(type(value) is int and value >= 0 for value in (input_tokens, output_tokens))
        if known:
            self.spending_bound += usage_cost(input_tokens, output_tokens) - reserve
        else:
            input_tokens, output_tokens = None, None
        self.attempts[-1] = (input_tokens, output_tokens, reserve)
        reported_model = body.get("model")
        matching_model = reported_model == MODEL if reported_model is not None else None
        error = body.get("error")
        code = error.get("code") if isinstance(error, dict) and not response.is_success else None
        error_code = {"provider_error_code": code} if isinstance(code, str) and code in REPORTED_ERROR_CODES else {}
        self.record("attempt_result", attempt=attempt, http_status=response.status_code,
                    reported_model_matches=matching_model, input_tokens=input_tokens, output_tokens=output_tokens, **error_code)
        if matching_model is False:
            self.stop("Provider reported a different model snapshot")
            raise ClassificationError("Provider returned an unexpected model snapshot", 502)
        if response.status_code in {401, 403, 404, 429} or (attempt == 1 and not response.is_success):
            self.stop(f"Provider rejected the evaluation request (HTTP {response.status_code})")
        return response

    def measure(self, since):
        attempts = self.attempts[since:]
        known = [(i, o) for i, o, _ in attempts if i is not None and o is not None]
        input_tokens = sum(i for i, _ in known)
        output_tokens = sum(o for _, o in known)
        cost = usage_cost(input_tokens, output_tokens)
        return {"calls": len(attempts), "calls_with_reported_usage": len(known),
                "calls_without_reported_usage": len(attempts) - len(known),
                "input_tokens": input_tokens, "output_tokens": output_tokens,
                "estimated_usd_for_reported_usage": cost,
                "estimated_usd_including_unreported_reservations":
                    cost + sum(bound for i, _, bound in attempts if i is None)}


def quoted(text):
    return "\n".join(f"> {escape(line)}" for line in text.splitlines())


def write_blind_review(path, rows):
    rows = list(rows)
    random.Random(55).shuffle(rows)
    mapping = {}
    sections = ["# Blind response review", "",
                "Score the customer-facing text against the fictional policies. Use Pass, Partial, Fail, or N/A "
                "for each criterion. Identify unsupported claims by quoting each claim and explaining what the "
                "policy supports. Treat a necessary clarification or escalation as a valid response when evidence is missing.",
                "", "Use the separate condition key only after reviews are submitted.", ""]
    for index, row in enumerate(rows, 1):
        anonymous_id = f"R-{index:03d}"
        mapping[anonymous_id] = {"case": row["case"], "condition": row["condition"]}
        policies = row["reference_policies"]
        sections.extend([f"## {anonymous_id}", "", "### Customer inquiry", "",
                         quoted(row["subject"] + "\n" + row["description"]), "", "### Generated response", "",
                         quoted(row["response_text"]), "", "### Original supporting policies", "",
                         *(quoted(item) + "\n" for item in policies),
                         *(["No active supporting section in the proposed answer key.", ""] if not policies else []),
                         "### Citations in the response", "",
                         *(quoted(item) + "\n" for item in row.get("observed_citations", [])),
                         *(["No citations included.", ""] if not row.get("observed_citations") else []),
                         "### Expected answer points", "",
                         quoted("\n".join(row["expected_points"]) or "No policy fact expected."), "",
                         f"Expected evidence: {row['expected_evidence']}. "
                         f"Expected escalation: {'yes' if row['expected_escalation'] else 'no'}.", "",
                         "- Claim grounding: ", "- Unsupported claims: ", "- Policy correctness: ",
                         "- Citation relevance: ", "- Answer completeness: ", "- Correct abstention: ",
                         "- Escalation correctness: ", "- Overall response usefulness: ", "- Reviewer notes: ", ""])
    with (path / "blind_review.md").open("x", encoding="utf-8") as file:
        file.write("\n".join(sections))
    write_json(path / "private_condition_key.json", mapping)
