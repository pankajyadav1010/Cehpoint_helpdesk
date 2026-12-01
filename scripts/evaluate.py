"""Evaluate language/script detection and classification on the 600-ticket dataset.

Run from the project root:
    python -m scripts.evaluate
    python -m scripts.evaluate --json
"""

import argparse
import json
from pathlib import Path

from app.services.evaluation import DEFAULT_DATASET_PATH, evaluate_dataset


def _format_pct(value: float) -> str:
    return f"{value * 100:6.2f}%"


def _print_table(report: dict) -> None:
    print(f"Dataset: {report['dataset']} ({report['total_tickets']} tickets)")
    print(f"Metric : {report['definition']}\n")

    header = f"{'Slice':<24} {'Total':>5} {'Language':>10} {'Script':>10} {'Category':>10} {'Urgency':>10}"
    print(header)
    print("-" * len(header))

    ov = report["overall"]
    print(
        f"{'Overall':<24} {ov['total']:>5} "
        f"{_format_pct(ov['language_accuracy']):>10} "
        f"{_format_pct(ov['script_accuracy']):>10} "
        f"{_format_pct(ov['category_accuracy']):>10} "
        f"{_format_pct(ov['urgency_accuracy']):>10}"
    )

    print("\nPer-Language Accuracy:")
    print(header)
    print("-" * len(header))
    for lang, stats in report["by_language"].items():
        print(
            f"{lang:<24} {stats['total']:>5} "
            f"{_format_pct(stats['language_accuracy']):>10} "
            f"{_format_pct(stats['script_accuracy']):>10} "
            f"{_format_pct(stats['category_accuracy']):>10} "
            f"{_format_pct(stats['urgency_accuracy']):>10}"
        )

    print("\nPer-Script/Form Accuracy:")
    print(header)
    print("-" * len(header))
    for form, stats in report["by_script_form"].items():
        print(
            f"{form:<24} {stats['total']:>5} "
            f"{_format_pct(stats['language_accuracy']):>10} "
            f"{_format_pct(stats['script_accuracy']):>10} "
            f"{_format_pct(stats['category_accuracy']):>10} "
            f"{_format_pct(stats['urgency_accuracy']):>10}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate detector and classifier on the 600-ticket dataset."
    )
    parser.add_argument(
        "--dataset",
        type=Path,
        default=DEFAULT_DATASET_PATH,
        help="Path to labelled JSON dataset.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable JSON output.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional path to write the JSON report.",
    )
    args = parser.parse_args()

    report = evaluate_dataset(dataset_path=args.dataset)
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        _print_table(report)


if __name__ == "__main__":
    main()
