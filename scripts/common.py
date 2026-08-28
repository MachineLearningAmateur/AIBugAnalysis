from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
from typing import Any, Iterable

import jsonschema


REPO_ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = REPO_ROOT / "data" / "pr_manifest.csv"
PACKET_DIR = REPO_ROOT / "data" / "evidence_packets"
SNAPSHOT_PATH = REPO_ROOT / "data" / "evidence_snapshot_manifest.json"
RUBRIC_PATH = REPO_ROOT / "docs" / "aidev_review_rubric.md"
REVIEW_SCHEMA_PATH = REPO_ROOT / "schemas" / "review_result.schema.json"
PACKET_SCHEMA_PATH = REPO_ROOT / "schemas" / "evidence_packet.schema.json"
REVIEWERS = {"codex", "claude"}


class ValidationFailure(ValueError):
    pass


def read_json(path: Path) -> Any:
    try:
        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle)
    except json.JSONDecodeError as exc:
        raise ValidationFailure(f"Malformed JSON in {path}: {exc}") from exc


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")
    temporary.replace(path)


def canonical_json_line(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def manifest_rows(path: Path = MANIFEST_PATH) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    expected = {"case_id", "repo", "pr_number", "pr_url", "source_agent"}
    if not rows or set(rows[0]) != expected:
        raise ValidationFailure(f"Manifest columns must be exactly {sorted(expected)}")
    ids = [row["case_id"] for row in rows]
    prs = [(row["repo"], row["pr_number"]) for row in rows]
    if len(rows) != 100 or len(set(ids)) != 100 or len(set(prs)) != 100:
        raise ValidationFailure("Manifest must contain exactly 100 unique case IDs and PRs")
    if ids != [f"{index:03d}" for index in range(1, 101)]:
        raise ValidationFailure("Manifest case IDs must be ordered 001 through 100")
    return rows


def load_schema(path: Path) -> dict[str, Any]:
    schema = read_json(path)
    jsonschema.Draft202012Validator.check_schema(schema)
    return schema


def schema_errors(instance: Any, schema: dict[str, Any]) -> list[str]:
    validator = jsonschema.Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(instance), key=lambda error: list(error.absolute_path))
    messages = []
    for error in errors:
        location = ".".join(str(part) for part in error.absolute_path) or "<root>"
        messages.append(f"{location}: {error.message}")
    return messages


def validate_schema(instance: Any, schema: dict[str, Any], label: str) -> None:
    errors = schema_errors(instance, schema)
    if errors:
        raise ValidationFailure(f"{label} failed schema validation:\n- " + "\n- ".join(errors))


def evidence_ids(packet: dict[str, Any]) -> set[str]:
    ids = [entry["evidence_id"] for entry in packet["evidence_index"]]
    if len(ids) != len(set(ids)):
        raise ValidationFailure(f"Packet {packet.get('case_id')} contains duplicate evidence IDs")
    return set(ids)


def reviewer_dir(reviewer: str) -> Path:
    if reviewer not in REVIEWERS:
        raise ValidationFailure(f"Reviewer must be one of {sorted(REVIEWERS)}")
    return REPO_ROOT / "reviews" / reviewer


def sorted_case_files(directory: Path) -> Iterable[Path]:
    return sorted(directory.glob("*.json"), key=lambda path: path.stem)
