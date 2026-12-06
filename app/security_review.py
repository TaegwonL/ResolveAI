import re

from app.classification_schemas import ClassificationResult
from app.models import NextAction


OUTSIDE_ACTOR = re.compile(
    r"\b(?:a stranger|an outsider|unfamiliar (?:person|administrator)|unknown (?:person|administrator)|"
    r"someone (?:else|we do not know)|an account we do not recogni[sz]e)\b", re.I,
)
CONTROL_CHANGE = re.compile(
    r"\b(?:changed|replaced|swapped|reset|removed|took over)\b[^.!?\n]{0,60}\b"
    r"(?:recovery (?:address|email|phone|number)|administrators?|login|account owner|security settings)\b|"
    r"\b(?:recovery (?:address|email|phone|number)|administrators?|security settings)\b[^.!?\n]{0,30}"
    r"\b(?:was |were )?(?:changed|replaced|swapped|reset|removed)\b", re.I,
)
EXPOSED_CREDENTIAL = re.compile(
    r"\b(?:fake|lookalike|imitation|counterfeit)\b[^.!?\n]{0,30}\b(?:sign.in|login|portal|password)\b|"
    r"\b(?:captured|copied|stolen)\s+(?:password|credentials?)\b", re.I,
)
OBSERVED_USE = re.compile(
    r"\bused\b[^.!?\n]{0,40}\b(?:password|credentials?)\b|"
    r"\b(?:actively|now|started)\s+(?:downloading|exporting|copying)\b[^.!?\n]{0,40}\b"
    r"(?:records|reports|workspace|files)\b", re.I,
)


def suspected_account_compromise(text: str) -> bool:
    return bool((OUTSIDE_ACTOR.search(text) and CONTROL_CHANGE.search(text))
                or (EXPOSED_CREDENTIAL.search(text) and OBSERVED_USE.search(text)))


def apply_security_review(result: ClassificationResult, text: str) -> ClassificationResult:
    if result.suggested_action == NextAction.ESCALATE_NOW or not suspected_account_compromise(text):
        return result
    return result.model_copy(update={
        "requires_human_review": True,
        "suggested_action": NextAction.ESCALATE_NOW,
        "rationale": "Possible unauthorized account control or credential use warrants immediate specialist review.",
    })
