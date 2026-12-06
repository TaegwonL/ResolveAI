import argparse
import json
import math
from collections import Counter
from statistics import mean, median
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.classifiers import ClassificationError, Classifier, LLMClassifier, RuleBasedClassifier
from app.llm_provider import configured_provider
from app.models import Category, ClassificationPriority
from app.schemas import TicketCreate
from scripts.seed_demo import DATA_FILE


EVALUATION_DIR = DATA_FILE.parents[1] / "evaluation"
DATASETS = {
    "development": (DATA_FILE, EVALUATION_DIR / "ticket_labels.json"),
    "holdout": (EVALUATION_DIR / "holdout_tickets.json", EVALUATION_DIR / "holdout_labels.json"),
}
LIMITATION = "Small English synthetic dataset with proposed labels and no independent human validation."


class ExpectedLabels(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_category: Category
    expected_priority: ClassificationPriority


class EvaluationTicket(TicketCreate):
    key: Annotated[str, StringConstraints(pattern=r"^(?:demo|hold)-[0-9]+$")]


class EvaluationDataset(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dataset_version: int
    tickets: list[EvaluationTicket]


def load_dataset(split: str) -> tuple[EvaluationDataset, dict[str, ExpectedLabels]]:
    tickets_file, labels_file = DATASETS[split]
    dataset = EvaluationDataset.model_validate_json(tickets_file.read_text(encoding="utf-8"))
    raw = json.loads(labels_file.read_text(encoding="utf-8"))
    if raw["dataset_version"] != dataset.dataset_version:
        raise ValueError("Dataset and labels have different versions")
    keys = {ticket.key for ticket in dataset.tickets}
    if not keys or len(keys) != len(dataset.tickets) or keys != raw["labels"].keys():
        raise ValueError("Ticket keys and label keys must match one to one")

    labels = {}
    for key, values in raw["labels"].items():
        normalized = dict(values)
        if split == "development" and normalized["expected_priority"] == "URGENT":
            normalized["expected_priority"] = "CRITICAL"
        labels[key] = ExpectedLabels.model_validate(normalized)
    return dataset, labels


def ratio(numerator: int, denominator: int) -> float:
    return numerator / denominator if denominator else 0.0


def evaluate(classifier: Classifier, split: str) -> dict:
    dataset, labels = load_dataset(split)
    matrix = {category: dict.fromkeys([*Category, "FAILED"], 0) for category in Category}
    priorities = Counter()
    latencies = []
    failures = 0
    model_identity = None
    for case in dataset.tickets:
        expected = labels[case.key]
        try:
            result = classifier.classify(TicketCreate(subject=case.subject, description=case.description))
        except ClassificationError:
            failures += 1
            matrix[expected.expected_category]["FAILED"] += 1
            continue
        model_identity = {"method": result.classification_method, "provider": result.provider, "model": result.model}
        matrix[expected.expected_category][result.category] += 1
        priorities[expected.expected_priority, result.priority] += 1
        latencies.append(result.processing_time_ms)

    per_category = {}
    for category in Category:
        true_positives = matrix[category][category]
        precision = ratio(true_positives, sum(row[category] for row in matrix.values()))
        recall = ratio(true_positives, sum(matrix[category].values()))
        per_category[category] = {"precision": precision, "recall": recall,
                                  "f1": 2 * precision * recall / (precision + recall) if precision + recall else 0.0}
    size = len(dataset.tickets)
    critical = ClassificationPriority.CRITICAL
    critical_cases = sum(label.expected_priority == critical for label in labels.values())
    latencies.sort()
    return {
        "split": split,
        "dataset_version": dataset.dataset_version,
        "dataset_size": size,
        "limitations": LIMITATION,
        "classifier": model_identity,
        "category_accuracy": ratio(sum(matrix[category][category] for category in Category), size),
        "category_macro_f1": mean(item["f1"] for item in per_category.values()),
        "per_category": per_category,
        "category_confusion_matrix": matrix,
        "priority_accuracy": ratio(sum(priorities[priority, priority] for priority in ClassificationPriority), size),
        "critical_cases": critical_cases,
        "critical_correct": priorities[critical, critical],
        "critical_recall": ratio(priorities[critical, critical], critical_cases) if critical_cases else None,
        "average_processing_time_ms": mean(latencies) if latencies else None,
        "median_processing_time_ms": median(latencies) if latencies else None,
        "p95_processing_time_ms": latencies[math.ceil(0.95 * len(latencies)) - 1] if latencies else None,
        "failed_classifications": failures,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate ResolveAI classifiers on synthetic tickets")
    parser.add_argument("--split", choices=DATASETS, default="holdout")
    parser.add_argument("--method", choices=("rule-based", "llm"), default="rule-based")
    args = parser.parse_args()
    try:
        classifier = LLMClassifier(configured_provider()) if args.method == "llm" else RuleBasedClassifier()
    except ClassificationError as error:
        parser.exit(2, f"Not Evaluated: {error}\n")
    results = evaluate(classifier, args.split)
    print(json.dumps(results, indent=2, allow_nan=False))
    if results["failed_classifications"] == results["dataset_size"]:
        parser.exit(1, "No successful classifications.\n")


if __name__ == "__main__":
    main()
