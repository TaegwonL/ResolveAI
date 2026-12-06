import json
import os
from dataclasses import dataclass, field
from threading import Lock
from urllib.parse import urlsplit

import httpx

from app.classification_schemas import Prediction
from app.classifiers import ClassificationError


def response_schema() -> dict:
    schema = Prediction.model_json_schema()
    # Validate rationale length and control characters locally across compatible providers.
    rationale = schema["properties"]["rationale"]
    for key in ("maxLength", "minLength", "pattern"):
        rationale.pop(key, None)
    return schema


def credential_in_output(content: str, key: str) -> bool:
    if key in content:
        return True
    try:
        pending = [json.loads(content)]
    except (ValueError, RecursionError):
        return False
    while pending:
        value = pending.pop()
        if isinstance(value, str) and key in value:
            return True
        if isinstance(value, list):
            pending.extend(value)
        elif isinstance(value, dict):
            pending.extend(value)
            pending.extend(value.values())
    return False


@dataclass(frozen=True)
class StructuredCompletion:
    content: str
    input_tokens: int | None
    output_tokens: int | None


class AttemptBudget:
    def __init__(self):
        self.count = 0
        self.lock = Lock()

    def reserve(self, limit: int):
        with self.lock:
            if self.count >= limit:
                raise ClassificationError("LLM call limit reached for this process", 429)
            self.count += 1


process_budget = AttemptBudget()


@dataclass(frozen=True)
class ChatCompletionsProvider:
    endpoint: str
    key: str = field(repr=False)
    model: str
    provider: str = "openai-compatible"
    transport: httpx.BaseTransport | None = field(default=None, repr=False, compare=False)
    timeout: float = 8
    max_retries: int = 1
    max_output_tokens: int = 512
    max_calls: int = 20
    max_input_bytes: int = 12000
    budget: AttemptBudget = field(default_factory=AttemptBudget, repr=False, compare=False)

    def complete(self, *, instructions: str, ticket: dict[str, str]) -> str:
        return self.structured(instructions=instructions, material=ticket, schema=response_schema(),
                               schema_name="ticket_classification").content

    def structured(self, *, instructions: str, material: dict, schema: dict, schema_name: str) -> StructuredCompletion:
        user_content = json.dumps(material, ensure_ascii=False)
        if self.key and self.key in user_content:
            raise ClassificationError("LLM request contains a credential and was blocked", 422)
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": instructions},
                {"role": "user", "content": user_content},
            ],
            "response_format": {"type": "json_schema", "json_schema": {
                "name": schema_name, "strict": True, "schema": schema,
            }},
            "max_completion_tokens": self.max_output_tokens,
            "store": False,
        }
        if len(json.dumps(payload, ensure_ascii=False).encode("utf-8")) > self.max_input_bytes:
            raise ClassificationError("LLM request exceeds the local input limit", 422)
        with httpx.Client(timeout=httpx.Timeout(self.timeout, connect=min(3, self.timeout)), trust_env=False,
                          follow_redirects=False, transport=self.transport) as client:
            for attempt in range(self.max_retries + 1):
                self.budget.reserve(self.max_calls)
                try:
                    response = client.post(self.endpoint, json=payload,
                                           headers={"Authorization": f"Bearer {self.key}"})
                except httpx.TimeoutException:
                    if attempt < self.max_retries:
                        continue
                    raise ClassificationError("LLM provider timed out", 504) from None
                except httpx.TransportError:
                    if attempt < self.max_retries:
                        continue
                    raise ClassificationError("LLM provider is unavailable", 502) from None
                if response.status_code == 429 or response.status_code >= 500:
                    if attempt < self.max_retries:
                        continue
                if not response.is_success:
                    raise ClassificationError("LLM provider rejected or could not complete the request", 502)
                output = self.extract_response(response)
                if self.key and credential_in_output(output.content, self.key):
                    raise ClassificationError("LLM returned prohibited credential content", 502)
                return output
        raise ClassificationError("LLM provider is unavailable", 502)

    @staticmethod
    def extract_response(response: httpx.Response) -> StructuredCompletion:
        try:
            data = response.json()
            choice = data["choices"][0]
            message = choice["message"]
            content = message["content"]
            if choice.get("finish_reason") != "stop" or message.get("refusal") or not isinstance(content, str):
                raise ValueError
        except (ValueError, TypeError, IndexError, KeyError, AttributeError):
            raise ClassificationError("LLM returned an incomplete or invalid response", 502) from None
        usage = data.get("usage") or {}
        counts = [usage.get(key) if isinstance(usage, dict) else None for key in ("prompt_tokens", "completion_tokens")]
        valid = [value if type(value) is int and value >= 0 else None for value in counts]
        return StructuredCompletion(content, *valid)


def setting(name: str, default: str = "") -> str:
    return os.getenv(f"RESOLVEAI_LLM_{name}", os.getenv(f"LLM_{name}", default)).strip()


def configured_provider() -> ChatCompletionsProvider:
    if setting("ENABLED").lower() != "true":
        raise ClassificationError("LLM classification is disabled. Use Rule-based mode or configure an approved provider.", 503)
    key = setting("API_KEY", os.getenv("OPENAI_API_KEY", ""))
    model = setting("MODEL")
    provider = setting("PROVIDER", "openai-compatible").lower()
    base_url = setting("BASE_URL", "https://api.openai.com/v1").rstrip("/")
    if not key or not model:
        raise ClassificationError("LLM classification requires RESOLVEAI_LLM_API_KEY and RESOLVEAI_LLM_MODEL", 503)
    try:
        url = urlsplit(base_url)
        valid_url = url.scheme == "https" and url.hostname and not (url.username or url.password or url.query or url.fragment)
        _ = url.port  # Reject malformed ports before sending credentials.
    except ValueError:
        valid_url = False
    if (not valid_url or provider not in {"openai", "openai-compatible"} or len(model) > 120 or key in model
            or not key.isascii() or not key.isprintable() or " " in key):
        raise ClassificationError("LLM provider settings are invalid", 503)
    if provider == "openai" and base_url != "https://api.openai.com/v1":
        raise ClassificationError("OpenAI provider requires the official API endpoint", 503)
    try:
        timeout = float(setting("TIMEOUT", "8"))
        retries = int(setting("MAX_RETRIES", "1"))
        max_output = int(setting("MAX_OUTPUT_TOKENS", "512"))
        max_calls = int(setting("MAX_CALLS", "20"))
        max_input = int(setting("MAX_INPUT_BYTES", "12000"))
        if not (1 <= timeout <= 60 and 0 <= retries <= 2 and 64 <= max_output <= 2048
                and 1 <= max_calls <= 120 and 1024 <= max_input <= 16000):
            raise ValueError
    except ValueError:
        raise ClassificationError("LLM timeout, token, input, retry or call settings are invalid", 503) from None
    return ChatCompletionsProvider(f"{base_url}/chat/completions", key, model, provider=provider,
                                   timeout=timeout, max_retries=retries, max_output_tokens=max_output,
                                   max_calls=max_calls, max_input_bytes=max_input, budget=process_budget)
