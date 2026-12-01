from collections import defaultdict
from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any

from app.services.classifier import TicketClassifier, classify_ticket
from app.services.language import detect_language_and_script

DEFAULT_DATASET_PATH = (
    Path(__file__).resolve().parent.parent.parent / "data" / "sample_tickets.json"
)


@dataclass(frozen=True)
class MetricSlice:
    """Exact counts and unrounded accuracy = correct / total for a slice."""

    total: int
    language_correct: int
    script_correct: int
    category_correct: int
    urgency_correct: int
    language_accuracy: float
    script_accuracy: float
    category_accuracy: float
    urgency_accuracy: float


def _build_slice(counts: dict[str, int]) -> MetricSlice:
    total = counts["total"]
    if total == 0:
        return MetricSlice(0, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0)
    return MetricSlice(
        total=total,
        language_correct=counts["language_correct"],
        script_correct=counts["script_correct"],
        category_correct=counts["category_correct"],
        urgency_correct=counts["urgency_correct"],
        language_accuracy=counts["language_correct"] / total,
        script_accuracy=counts["script_correct"] / total,
        category_accuracy=counts["category_correct"] / total,
        urgency_accuracy=counts["urgency_correct"] / total,
    )


def evaluate_dataset(
    dataset_path: Path = DEFAULT_DATASET_PATH,
    classifier: TicketClassifier | None = None,
) -> dict[str, Any]:
    """Evaluate language/script detection and classification on the labelled dataset."""
    records = json.loads(dataset_path.read_text(encoding="utf-8"))

    overall_counts = {
        "total": 0,
        "language_correct": 0,
        "script_correct": 0,
        "category_correct": 0,
        "urgency_correct": 0,
    }
    by_language: dict[str, dict[str, int]] = defaultdict(
        lambda: {
            "total": 0,
            "language_correct": 0,
            "script_correct": 0,
            "category_correct": 0,
            "urgency_correct": 0,
        }
    )
    by_script_form: dict[str, dict[str, int]] = defaultdict(
        lambda: {
            "total": 0,
            "language_correct": 0,
            "script_correct": 0,
            "category_correct": 0,
            "urgency_correct": 0,
        }
    )

    for item in records:
        subject = item["subject"]
        message = item["message"]
        lang_pred = detect_language_and_script(f"{subject}\n{message}")
        cls_pred = (
            classifier.classify(subject, message)
            if classifier is not None
            else classify_ticket(subject, message)
        )

        lang_ok = int(lang_pred.language == item["language"])
        script_ok = int(lang_pred.script == item["script"])
        cat_ok = int(cls_pred.category == item["category"])
        urg_ok = int(cls_pred.urgency == item["urgency"])

        script_key = f"{item['language']} / {item['script']}"
        for bucket in (overall_counts, by_language[item["language"]], by_script_form[script_key]):
            bucket["total"] += 1
            bucket["language_correct"] += lang_ok
            bucket["script_correct"] += script_ok
            bucket["category_correct"] += cat_ok
            bucket["urgency_correct"] += urg_ok

    return {
        "dataset": str(dataset_path),
        "total_tickets": overall_counts["total"],
        "definition": "accuracy = correct_predictions / total_evaluated_predictions",
        "overall": asdict(_build_slice(overall_counts)),
        "by_language": {
            lang: asdict(_build_slice(counts))
            for lang, counts in sorted(by_language.items())
        },
        "by_script_form": {
            form: asdict(_build_slice(counts))
            for form, counts in sorted(by_script_form.items())
        },
    }
