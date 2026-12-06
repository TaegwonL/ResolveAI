import json
from pathlib import Path

from app.classifiers import RuleBasedClassifier
from app.models import Category, ClassificationPriority, NextAction
from app.schemas import TicketCreate
from app.security_review import apply_security_review
from scripts.evaluate_classification import load_dataset


DATA = Path(__file__).resolve().parents[1] / "data" / "evaluation"


def rates(rows, expected, observed):
    tp = sum(row[expected] and row[observed] for row in rows)
    fp = sum(not row[expected] and row[observed] for row in rows)
    positives = sum(row[expected] for row in rows)
    negatives = len(rows) - positives
    return {"true_positives": tp, "false_positives": fp, "positive_cases": positives, "negative_cases": negatives,
            "recall": tp / positives, "precision": tp / (tp + fp) if tp + fp else None,
            "false_positive_rate": fp / negatives}


def evaluate_security():
    samples = json.loads((DATA / "security_questions.json").read_text(encoding="utf-8"))
    answers = json.loads((DATA / "security_labels.json").read_text(encoding="utf-8"))
    if samples["version"] != answers["version"] or samples["tickets"].keys() != answers["labels"].keys():
        raise ValueError("Security questions and answer key must have matching versions and IDs")
    baseline = RuleBasedClassifier()
    rows = []
    for key, (subject, description) in samples["tickets"].items():
        category, priority, escalation = answers["labels"][key]
        expected_priority = ClassificationPriority(priority)
        ticket = TicketCreate(subject=subject, description=description)
        base = baseline.classify(ticket)
        guarded = apply_security_review(base, f"{ticket.subject}\n{ticket.description}")
        rows.append({"id": key, "category_correct": base.category == Category(category),
                     "priority_correct": base.priority == expected_priority,
                     "expected_critical": expected_priority == ClassificationPriority.CRITICAL,
                     "observed_critical": base.priority == ClassificationPriority.CRITICAL,
                     "expected_escalation": escalation,
                     "baseline_escalates": base.suggested_action == NextAction.ESCALATE_NOW,
                     "guarded_escalates": guarded.suggested_action == NextAction.ESCALATE_NOW,
                     "expected_category": category, "observed_category": base.category,
                     "expected_priority": priority, "observed_priority": base.priority})

    original, _ = load_dataset("holdout")
    known = []
    for item in original.tickets:
        if item.key in {"hold-006", "hold-010"}:
            base = baseline.classify(item)
            guarded = apply_security_review(base, f"{item.subject}\n{item.description}")
            known.append({"id": item.key, "priority": base.priority, "baseline_action": base.suggested_action,
                          "guarded_action": guarded.suggested_action})
    return {"dataset_version": samples["version"], "case_count": len(rows),
            "category_accuracy_both": sum(row["category_correct"] for row in rows) / len(rows),
            "priority_accuracy_both": sum(row["priority_correct"] for row in rows) / len(rows),
            "critical_both": rates(rows, "expected_critical", "observed_critical"),
            "baseline_escalation": rates(rows, "expected_escalation", "baseline_escalates"),
            "guarded_escalation": rates(rows, "expected_escalation", "guarded_escalates"),
            "known_regressions": known, "cases": rows}


if __name__ == "__main__":
    print(json.dumps(evaluate_security(), indent=2, allow_nan=False))
