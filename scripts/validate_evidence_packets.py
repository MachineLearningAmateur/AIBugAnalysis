from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from common import (
    PACKET_DIR,
    PACKET_SCHEMA_PATH,
    REPO_ROOT,
    SNAPSHOT_PATH,
    ValidationFailure,
    evidence_ids,
    load_schema,
    manifest_rows,
    read_json,
    sha256_file,
    validate_schema,
)


FORBIDDEN_PACKET_KEYS = {
    "source_agent", "outcome_classification", "failure_pattern", "verification_level",
    "evidence_strength", "prior_label", "gold_label", "consensus_label", "execution_status",
    "verified_failure", "reclassified",
}
FORBIDDEN_SOURCE_PARTS = {"analysis", "processed", "review", "annotations"}


def walk_keys(value: Any) -> set[str]:
    keys: set[str] = set()
    if isinstance(value, dict):
        for key, child in value.items():
            keys.add(str(key).lower())
            keys.update(walk_keys(child))
    elif isinstance(value, list):
        for child in value:
            keys.update(walk_keys(child))
    return keys


def content_evidence_ids(packet: dict[str, Any]) -> set[str]:
    ids: set[str] = set()
    for key, value in packet.items():
        if key == "evidence_index":
            continue
        stack = [value]
        while stack:
            current = stack.pop()
            if isinstance(current, dict):
                evidence_id = current.get("evidence_id")
                if evidence_id:
                    if evidence_id in ids:
                        raise ValidationFailure(f"Packet {packet['case_id']} repeats evidence ID {evidence_id}")
                    ids.add(evidence_id)
                stack.extend(current.values())
            elif isinstance(current, list):
                stack.extend(current)
    return ids


def validate_packets(packet_dir: Path = PACKET_DIR, snapshot_path: Path = SNAPSHOT_PATH) -> None:
    rows = manifest_rows()
    expected_ids = [row["case_id"] for row in rows]
    schema = load_schema(PACKET_SCHEMA_PATH)
    snapshot = read_json(snapshot_path)
    if snapshot.get("packet_count") != 100 or not isinstance(snapshot.get("packets"), list):
        raise ValidationFailure("Snapshot manifest must describe exactly 100 packets")
    entries = snapshot["packets"]
    entry_ids = [entry.get("case_id") for entry in entries]
    if entry_ids != expected_ids or len(set(entry_ids)) != 100:
        raise ValidationFailure("Snapshot case IDs must match the ordered PR manifest exactly")
    packet_files = sorted(path.stem for path in packet_dir.glob("*.json"))
    if packet_files != expected_ids:
        raise ValidationFailure("Evidence packet directory must contain exactly 001.json through 100.json")
    manifest_by_id = {row["case_id"]: row for row in rows}
    for entry in entries:
        case_id = entry["case_id"]
        expected_relative = f"data/evidence_packets/{case_id}.json"
        if entry.get("packet_path") != expected_relative:
            raise ValidationFailure(f"Snapshot packet path mismatch for {case_id}")
        packet_path = REPO_ROOT / entry["packet_path"]
        if sha256_file(packet_path) != entry.get("sha256"):
            raise ValidationFailure(f"Packet hash mismatch for {case_id}")
        sources = entry.get("source_files")
        if not isinstance(sources, list) or not sources:
            raise ValidationFailure(f"No frozen source-file list for {case_id}")
        for source in sources:
            parts = {part.lower() for part in Path(source).parts}
            if parts & FORBIDDEN_SOURCE_PARTS:
                raise ValidationFailure(f"Forbidden labeled/analysis source in {case_id}: {source}")
        packet = read_json(packet_path)
        validate_schema(packet, schema, f"packet {case_id}")
        row = manifest_by_id[case_id]
        if (packet["case_id"], packet["repo"], str(packet["pr_number"]), packet["pr_url"]) != (
            row["case_id"], row["repo"], row["pr_number"], row["pr_url"]
        ):
            raise ValidationFailure(f"Packet identity mismatch for {case_id}")
        forbidden = walk_keys(packet) & FORBIDDEN_PACKET_KEYS
        if forbidden:
            raise ValidationFailure(f"Blind packet {case_id} contains forbidden keys: {sorted(forbidden)}")
        indexed = evidence_ids(packet)
        actual = content_evidence_ids(packet)
        if indexed != actual:
            raise ValidationFailure(f"Evidence index mismatch for {case_id}: missing={sorted(actual-indexed)}, extra={sorted(indexed-actual)}")
    print("Validated 100 frozen evidence packets: schema, identities, hashes, neutral source boundary, and evidence IDs all pass")


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate frozen blind-review evidence packets")
    parser.add_argument("--packet-dir", type=Path, default=PACKET_DIR)
    parser.add_argument("--snapshot", type=Path, default=SNAPSHOT_PATH)
    args = parser.parse_args()
    try:
        validate_packets(args.packet_dir, args.snapshot)
    except (ValidationFailure, FileNotFoundError) as exc:
        raise SystemExit(str(exc)) from exc


if __name__ == "__main__":
    main()
