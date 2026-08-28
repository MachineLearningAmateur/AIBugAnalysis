from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import argparse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from common import (
    MANIFEST_PATH,
    PACKET_DIR,
    REVIEW_SCHEMA_PATH,
    RUBRIC_PATH,
    SNAPSHOT_PATH,
    ValidationFailure,
    canonical_json_line,
    evidence_ids,
    load_schema,
    manifest_rows,
    read_json,
    reviewer_dir,
    sha256_file,
    validate_schema,
    write_json,
)


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def expected_hashes() -> dict[str, str]:
    for path in (RUBRIC_PATH, MANIFEST_PATH, SNAPSHOT_PATH):
        if not path.is_file():
            raise ValidationFailure(f"Required frozen input is missing: {path}")
    return {
        "rubric_sha256": sha256_file(RUBRIC_PATH),
        "manifest_sha256": sha256_file(MANIFEST_PATH),
        "evidence_snapshot_manifest_sha256": sha256_file(SNAPSHOT_PATH),
    }


def validate_case(result: dict[str, Any], expected_case_id: str | None = None) -> None:
    validate_schema(result, load_schema(REVIEW_SCHEMA_PATH), f"review result {result.get('case_id', '<unknown>')}")
    case_id = result["case_id"]
    if expected_case_id and case_id != expected_case_id:
        raise ValidationFailure(f"Filename/case mismatch: expected {expected_case_id}, found {case_id}")
    packet_path = PACKET_DIR / f"{case_id}.json"
    packet = read_json(packet_path)
    available = evidence_ids(packet)
    unknown = set(result["supporting_evidence_ids"]) - available
    if unknown:
        raise ValidationFailure(f"Case {case_id} cites unknown evidence IDs: {sorted(unknown)}")
    if result["outcome_classification"] != "UNCLEAR" and not result["supporting_evidence_ids"]:
        raise ValidationFailure(f"Case {case_id} has a substantive judgment without evidence citations")


def collect_case_results(directory: Path, require_all: bool = False) -> list[dict[str, Any]]:
    expected_ids = [row["case_id"] for row in manifest_rows()]
    expected_set = set(expected_ids)
    files = sorted((directory / "cases").glob("*.json"), key=lambda path: path.stem)
    stems = [path.stem for path in files]
    if len(stems) != len(set(stems)):
        raise ValidationFailure("Duplicate per-case filenames")
    unknown_files = set(stems) - expected_set
    if unknown_files:
        raise ValidationFailure(f"Unknown case files: {sorted(unknown_files)}")
    results = []
    seen = set()
    for path in files:
        result = read_json(path)
        validate_case(result, path.stem)
        case_id = result["case_id"]
        if case_id in seen:
            raise ValidationFailure(f"Duplicate case ID {case_id}")
        seen.add(case_id)
        results.append(result)
    results.sort(key=lambda item: item["case_id"])
    if require_all:
        missing = expected_set - seen
        if len(results) != 100 or missing:
            raise ValidationFailure(f"Expected 100 cases; found {len(results)}; missing={sorted(missing)}")
    return results


def progress_record(reviewer: str, results: list[dict[str, Any]], complete: bool = False) -> dict[str, Any]:
    completed = [result["case_id"] for result in results]
    return {
        "reviewer": reviewer,
        "total_cases": 100,
        "completed_cases": len(completed),
        "last_completed_case": completed[-1] if completed else None,
        "remaining_cases": 100 - len(completed),
        "completed_case_ids": completed,
        "status": "COMPLETE" if complete else ("IN_PROGRESS" if completed else "NOT_STARTED"),
    }


def write_progress(reviewer: str, complete: bool = False) -> dict[str, Any]:
    directory = reviewer_dir(reviewer)
    results = collect_case_results(directory, require_all=complete)
    progress = progress_record(reviewer, results, complete)
    write_json(directory / "progress.json", progress)
    return progress


def validate_metadata(reviewer: str, require_complete: bool = False) -> dict[str, Any]:
    metadata_path = reviewer_dir(reviewer) / "review_metadata.json"
    metadata = read_json(metadata_path)
    required = {
        "reviewer", "model", "provider", "review_started_at", "review_completed_at", "rubric_path",
        "rubric_sha256", "manifest_sha256", "evidence_snapshot_manifest_sha256",
        "review_protocol_version", "blind_review",
    }
    if set(metadata) != required:
        raise ValidationFailure(f"Review metadata fields mismatch: expected {sorted(required)}")
    if metadata["reviewer"] != reviewer or metadata["rubric_path"] != "docs/aidev_review_rubric.md":
        raise ValidationFailure("Review metadata reviewer or rubric path mismatch")
    if metadata["review_protocol_version"] != "1.0" or metadata["blind_review"] is not True:
        raise ValidationFailure("Review metadata protocol/blind-review flags are invalid")
    for field in ("model", "provider", "review_started_at"):
        if not isinstance(metadata[field], str) or not metadata[field]:
            raise ValidationFailure(f"Review metadata field {field} must be a non-empty string")
    for field, expected in expected_hashes().items():
        if metadata[field] != expected:
            raise ValidationFailure(f"Review metadata {field} does not match the frozen shared file")
    if require_complete and not metadata["review_completed_at"]:
        raise ValidationFailure("Review completion timestamp is missing")
    if not require_complete and metadata["review_completed_at"] is not None:
        raise ValidationFailure("Unfinished review has an unexpected completion timestamp")
    return metadata


def initialize(reviewer: str, model: str, provider: str) -> None:
    directory = reviewer_dir(reviewer)
    metadata_path = directory / "review_metadata.json"
    if metadata_path.exists():
        raise ValidationFailure(f"Review is already initialized: {metadata_path}")
    if (directory / "COMPLETE").exists():
        raise ValidationFailure("Cannot initialize a completed review")
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "cases").mkdir(parents=True, exist_ok=True)
    metadata = {
        "reviewer": reviewer, "model": model or "UNKNOWN", "provider": provider or "UNKNOWN",
        "review_started_at": now(), "review_completed_at": None,
        "rubric_path": "docs/aidev_review_rubric.md", **expected_hashes(),
        "review_protocol_version": "1.0", "blind_review": True,
    }
    write_json(metadata_path, metadata)
    write_json(directory / "progress.json", progress_record(reviewer, []))
    print(f"Initialized blind review for {reviewer}; shared files remain read-only")


def save_case(reviewer: str, case_id: str) -> None:
    directory = reviewer_dir(reviewer)
    if (directory / "COMPLETE").exists():
        raise ValidationFailure("Completed reviews are immutable")
    validate_metadata(reviewer)
    if case_id not in {row["case_id"] for row in manifest_rows()}:
        raise ValidationFailure(f"Unknown case ID: {case_id}")
    path = directory / "cases" / f"{case_id}.json"
    result = read_json(path)
    validate_case(result, case_id)
    progress = write_progress(reviewer)
    print(f"Validated and recorded {reviewer} case {case_id}; {progress['remaining_cases']} remaining")


def deterministic_jsonl(results: list[dict[str, Any]]) -> str:
    return "".join(canonical_json_line(result) + "\n" for result in sorted(results, key=lambda item: item["case_id"]))


def rebuild_jsonl(directory: Path, results: list[dict[str, Any]]) -> Path:
    target = directory / "review_results.jsonl"
    temporary = target.with_name(f".{target.name}.tmp")
    temporary.write_text(deterministic_jsonl(results), encoding="utf-8", newline="\n")
    temporary.replace(target)
    return target


def validate_jsonl(path: Path, expected_results: list[dict[str, Any]]) -> None:
    if not path.is_file():
        raise ValidationFailure(f"Missing combined JSONL: {path}")
    parsed = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                raise ValidationFailure(f"Blank JSONL line {line_number}")
            try:
                import json
                parsed.append(json.loads(line))
            except ValueError as exc:
                raise ValidationFailure(f"Malformed JSONL line {line_number}: {exc}") from exc
    if parsed != sorted(expected_results, key=lambda item: item["case_id"]):
        raise ValidationFailure("Combined JSONL is not the deterministic projection of per-case files")


def finalize(reviewer: str) -> None:
    directory = reviewer_dir(reviewer)
    if (directory / "COMPLETE").exists():
        raise ValidationFailure("Review is already complete and immutable")
    metadata = validate_metadata(reviewer)
    results = collect_case_results(directory, require_all=True)
    jsonl_path = rebuild_jsonl(directory, results)
    validate_jsonl(jsonl_path, results)
    completed_at = now()
    metadata["review_completed_at"] = completed_at
    write_json(directory / "review_metadata.json", metadata)
    write_json(directory / "progress.json", progress_record(reviewer, results, complete=True))
    validate_metadata(reviewer, require_complete=True)
    hashes = expected_hashes()
    marker = (
        f"reviewer={reviewer}\n"
        "cases=100\n"
        "validation=passed\n"
        f"rubric_sha256={hashes['rubric_sha256']}\n"
        f"manifest_sha256={hashes['manifest_sha256']}\n"
        f"evidence_snapshot_manifest_sha256={hashes['evidence_snapshot_manifest_sha256']}\n"
        f"completed_at={completed_at}\n"
    )
    (directory / "COMPLETE").write_text(marker, encoding="utf-8", newline="\n")
    print(f"Completed and sealed {reviewer} review with 100 validated cases")


def status(reviewer: str) -> None:
    directory = reviewer_dir(reviewer)
    complete = (directory / "COMPLETE").is_file()
    results = collect_case_results(directory, require_all=complete)
    progress = progress_record(reviewer, results, complete=complete)
    write_json(directory / "progress.json", progress)
    print(f"{reviewer}: {progress['completed_cases']}/100 cases, status={progress['status']}, last={progress['last_completed_case']}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Incremental, resumable blind-review workflow")
    subparsers = parser.add_subparsers(dest="command", required=True)
    init_parser = subparsers.add_parser("init")
    init_parser.add_argument("--reviewer", choices=["codex", "claude"], required=True)
    init_parser.add_argument("--model", default="UNKNOWN")
    init_parser.add_argument("--provider", default="UNKNOWN")
    save_parser = subparsers.add_parser("save")
    save_parser.add_argument("--reviewer", choices=["codex", "claude"], required=True)
    save_parser.add_argument("--case-id", required=True)
    status_parser = subparsers.add_parser("status")
    status_parser.add_argument("--reviewer", choices=["codex", "claude"], required=True)
    final_parser = subparsers.add_parser("finalize")
    final_parser.add_argument("--reviewer", choices=["codex", "claude"], required=True)
    args = parser.parse_args()
    try:
        if args.command == "init":
            initialize(args.reviewer, args.model, args.provider)
        elif args.command == "save":
            save_case(args.reviewer, args.case_id)
        elif args.command == "status":
            status(args.reviewer)
        elif args.command == "finalize":
            finalize(args.reviewer)
    except (ValidationFailure, FileNotFoundError) as exc:
        raise SystemExit(str(exc)) from exc


if __name__ == "__main__":
    main()
