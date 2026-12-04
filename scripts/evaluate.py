"""Evaluate language/script detection and classification on the 1000-ticket dataset.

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

    header = (
        f"{'Language':<22} {'Total':>6} {'Language Accuracy':>18} "
        f"{'Script Accuracy':>16} {'Category Accuracy':>18} {'Urgency Accuracy':>17}"
    )
    sep = "-" * len(header)

    print("Per-Language Accuracy:")
    print(header)
    print(sep)
    for lang in ("english", "hindi", "bangla"):
        stats = report["by_language"].get(lang)
        if not stats:
            continue
        print(
            f"{lang.title():<22} {stats['total']:>6} "
            f"{_format_pct(stats['language_accuracy']):>18} "
            f"{_format_pct(stats['script_accuracy']):>16} "
            f"{_format_pct(stats['category_accuracy']):>18} "
            f"{_format_pct(stats['urgency_accuracy']):>17}"
        )
    ov = report["overall"]
    print(sep)
    print(
        f"{'Overall':<22} {ov['total']:>6} "
        f"{_format_pct(ov['language_accuracy']):>18} "
        f"{_format_pct(ov['script_accuracy']):>16} "
        f"{_format_pct(ov['category_accuracy']):>18} "
        f"{_format_pct(ov['urgency_accuracy']):>17}"
    )

    print("\nPer-Script / Form Breakdown:")
    script_header = (
        f"{'Language / Script':<22} {'Total':>6} {'Language Accuracy':>18} "
        f"{'Script Accuracy':>16} {'Category Accuracy':>18} {'Urgency Accuracy':>17}"
    )
    print(script_header)
    print("-" * len(script_header))
    for form, stats in report["by_script_form"].items():
        print(
            f"{form.title():<22} {stats['total']:>6} "
            f"{_format_pct(stats['language_accuracy']):>18} "
            f"{_format_pct(stats['script_accuracy']):>16} "
            f"{_format_pct(stats['category_accuracy']):>18} "
            f"{_format_pct(stats['urgency_accuracy']):>17}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate detector and classifier on the labelled ticket dataset."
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
