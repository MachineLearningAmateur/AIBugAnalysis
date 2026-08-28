from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any

from common import REPO_ROOT, ValidationFailure, reviewer_dir, write_json
from review_workflow import collect_case_results, validate_jsonl, validate_metadata


FIELDS = {
    "outcome": "outcome_classification",
    "pattern": "failure_pattern",
    "scope": "failure_scope",
    "verification": "verification_level",
}
DEFAULT_OUTPUT = REPO_ROOT / "analysis" / "cross_model"


def require_completed_reviews() -> None:
    missing = [str(reviewer_dir(name) / "COMPLETE") for name in ("codex", "claude") if not (reviewer_dir(name) / "COMPLETE").is_file()]
    if missing:
        raise ValidationFailure("Comparison is locked until both COMPLETE markers exist. Missing: " + ", ".join(missing))


def safe_output_directory(output: Path) -> Path:
    resolved = output.resolve()
    analysis_root = (REPO_ROOT / "analysis").resolve()
    reviews_root = (REPO_ROOT / "reviews").resolve()
    try:
        resolved.relative_to(analysis_root)
    except ValueError as exc:
        raise ValidationFailure("Comparison output must stay under analysis/") from exc
    try:
        resolved.relative_to(reviews_root)
    except ValueError:
        return resolved
    raise ValidationFailure("Comparison must never write into a reviewer directory")


def load_complete(reviewer: str) -> list[dict[str, Any]]:
    directory = reviewer_dir(reviewer)
    validate_metadata(reviewer, require_complete=True)
    results = collect_case_results(directory, require_all=True)
    validate_jsonl(directory / "review_results.jsonl", results)
    return results


def cohen_kappa(left: list[str], right: list[str]) -> float | None:
    if len(left) != len(right) or not left:
        return None
    count = len(left)
    observed = sum(a == b for a, b in zip(left, right)) / count
    left_counts = Counter(left)
    right_counts = Counter(right)
    labels = set(left_counts) | set(right_counts)
    expected = sum((left_counts[label] / count) * (right_counts[label] / count) for label in labels)
    if expected == 1.0:
        return None
    return (observed - expected) / (1.0 - expected)


def confusion(left: list[str], right: list[str]) -> tuple[list[str], dict[str, dict[str, int]]]:
    labels = sorted(set(left) | set(right))
    matrix = {row: {column: 0 for column in labels} for row in labels}
    for a, b in zip(left, right):
        matrix[a][b] += 1
    return labels, matrix


def write_confusion_csv(path: Path, labels: list[str], matrix: dict[str, dict[str, int]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["codex_label", *labels])
        writer.writeheader()
        for label in labels:
            writer.writerow({"codex_label": label, **matrix[label]})


def markdown_matrix(labels: list[str], matrix: dict[str, dict[str, int]]) -> str:
    header = "| Codex \\ Claude | " + " | ".join(labels) + " |"
    separator = "|---|" + "|".join("---:" for _ in labels) + "|"
    rows = ["| " + label + " | " + " | ".join(str(matrix[label][column]) for column in labels) + " |" for label in labels]
    return "\n".join([header, separator, *rows])


def compare(output_dir: Path = DEFAULT_OUTPUT) -> None:
    require_completed_reviews()
    output = safe_output_directory(output_dir)
    codex = load_complete("codex")
    claude = load_complete("claude")
    codex_by_id = {item["case_id"]: item for item in codex}
    claude_by_id = {item["case_id"]: item for item in claude}
    if codex_by_id.keys() != claude_by_id.keys():
        raise ValidationFailure("Reviewer case-ID sets do not match")
    output.mkdir(parents=True, exist_ok=True)
    metrics: dict[str, Any] = {"case_count": 100, "fields": {}}
    matrices: dict[str, tuple[list[str], dict[str, dict[str, int]]]] = {}
    for short_name, field in FIELDS.items():
        left = [codex_by_id[case_id][field] for case_id in sorted(codex_by_id)]
        right = [claude_by_id[case_id][field] for case_id in sorted(claude_by_id)]
        agreements = sum(a == b for a, b in zip(left, right))
        kappa = cohen_kappa(left, right)
        metrics["fields"][short_name] = {
            "field": field, "exact_agreements": agreements, "exact_agreement_rate": agreements / 100,
            "cohen_kappa": kappa, "kappa_applicable": kappa is not None,
        }
        labels, matrix = confusion(left, right)
        matrices[short_name] = (labels, matrix)
        write_confusion_csv(output / f"{short_name}_confusion.csv", labels, matrix)

    disagreement_rows = []
    for case_id in sorted(codex_by_id):
        left = codex_by_id[case_id]
        right = claude_by_id[case_id]
        disagreed = [field for field in FIELDS.values() if left[field] != right[field]]
        if disagreed:
            disagreement_rows.append({
                "case_id": case_id, "disagreed_fields": ";".join(disagreed),
                **{f"codex_{field}": left[field] for field in FIELDS.values()},
                **{f"claude_{field}": right[field] for field in FIELDS.values()},
            })
    disagreement_fields = ["case_id", "disagreed_fields"] + [f"{reviewer}_{field}" for reviewer in ("codex", "claude") for field in FIELDS.values()]
    with (output / "disagreements.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=disagreement_fields)
        writer.writeheader()
        writer.writerows(disagreement_rows)
    metrics["cases_with_any_disagreement"] = len(disagreement_rows)
    write_json(output / "agreement_metrics.json", metrics)

    lines = [
        "# Cross-model agreement", "",
        "This analysis compares the two sealed independent reviews without resolving or overwriting disagreements.", "",
        "## Agreement metrics", "",
        "| Field | Exact agreement | Rate | Cohen's κ |", "|---|---:|---:|---:|",
    ]
    for short_name in FIELDS:
        item = metrics["fields"][short_name]
        kappa_text = "not applicable" if item["cohen_kappa"] is None else f"{item['cohen_kappa']:.4f}"
        lines.append(f"| {item['field']} | {item['exact_agreements']}/100 | {item['exact_agreement_rate']:.1%} | {kappa_text} |")
    lines.extend(["", f"Cases with at least one disagreement: **{len(disagreement_rows)}**.", ""])
    for short_name, (labels, matrix) in matrices.items():
        lines.extend([f"## {FIELDS[short_name]} confusion", "", markdown_matrix(labels, matrix), ""])
    (output / "agreement_summary.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"Wrote agreement analysis to {output}; original reviewer outputs were not modified")


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare two sealed independent AIDev reviews")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    try:
        compare(args.output_dir)
    except (ValidationFailure, FileNotFoundError) as exc:
        raise SystemExit(str(exc)) from exc


if __name__ == "__main__":
    main()
