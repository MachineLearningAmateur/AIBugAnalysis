from __future__ import annotations

import argparse
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from common import (
    MANIFEST_PATH,
    PACKET_DIR,
    PACKET_SCHEMA_PATH,
    REPO_ROOT,
    SNAPSHOT_PATH,
    load_schema,
    manifest_rows,
    sha256_file,
    validate_schema,
    write_json,
)


DEFAULT_AIDEV_ROOT = Path(r"D:\Code Projects\algoverse\AIDev")
RAW_TABLES = {
    "pulls": "pull_request.parquet",
    "issues": "issue.parquet",
    "related": "related_issue.parquet",
    "comments": "pr_comments.parquet",
    "commits": "pr_commits.parquet",
    "reviews": "pr_reviews.parquet",
    "inline": "pr_review_comments_v2.parquet",
    "timeline": "pr_timeline.parquet",
}
FORBIDDEN_SOURCE_PARTS = {"analysis", "processed", "review", "annotations"}
LOG_STATE_MAP = {"base": "base", "agent": "agent", "corrected": "later"}
LOG_ID_MAP = {"base": "EXEC_BASE_LOG", "agent": "EXEC_AGENT_LOG", "corrected": "EXEC_LATER_LOG"}


def scalar(value: Any) -> Any:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if hasattr(value, "item"):
        value = value.item()
    return value


def text(value: Any) -> str | None:
    value = scalar(value)
    return None if value is None else str(value)


def integer(value: Any) -> int | None:
    value = scalar(value)
    return None if value is None else int(value)


def read_wrapper(path: Path) -> dict[str, Any] | list[Any] | None:
    if not path.exists():
        return None
    with path.open("r", encoding="utf-8") as handle:
        wrapper = json.load(handle)
    if not isinstance(wrapper, dict) or "data" not in wrapper:
        raise ValueError(f"Unexpected cached JSON wrapper: {path}")
    if wrapper.get("error") or int(wrapper.get("status") or 200) >= 400:
        return None
    return wrapper.get("data")


def safe_source(path: Path, aidev_root: Path) -> Path:
    resolved = path.resolve()
    data_root = (aidev_root / "data").resolve()
    try:
        relative = resolved.relative_to(data_root)
    except ValueError as exc:
        raise ValueError(f"Source escapes AIDev data directory: {resolved}") from exc
    if any(part.lower() in FORBIDDEN_SOURCE_PARTS for part in relative.parts):
        raise ValueError(f"Forbidden labeled/analysis source: {resolved}")
    return resolved


def load_tables(aidev_root: Path) -> tuple[dict[str, pd.DataFrame], list[Path]]:
    tables: dict[str, pd.DataFrame] = {}
    sources: list[Path] = []
    for key, filename in RAW_TABLES.items():
        path = safe_source(aidev_root / "data" / "raw" / filename, aidev_root)
        if not path.is_file():
            raise FileNotFoundError(path)
        tables[key] = pd.read_parquet(path)
        sources.append(path)
    return tables, sources


def cache_key(repo: str, pr_number: int) -> str:
    return f"{repo.replace('/', '__')}__{pr_number}"


def index_entry(evidence_id: str, category: str, description: str) -> dict[str, str]:
    return {"evidence_id": evidence_id, "category": category, "description": description}


def parse_log(path: Path, source_name: str) -> tuple[dict[str, Any], str | None]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    header: dict[str, str] = {}
    for line in raw.splitlines()[:20]:
        if ": " in line:
            key, value = line.split(": ", 1)
            header[key.strip()] = value.strip()
        if not line.strip():
            break
    def parse_bool(value: str | None) -> bool | None:
        if value is None:
            return None
        return value.lower() == "true"
    def parse_float(value: str | None) -> float | None:
        try:
            return float(value) if value is not None else None
        except ValueError:
            return None
    def parse_int(value: str | None) -> int | None:
        try:
            return int(value) if value is not None else None
        except ValueError:
            return None
    neutral_log = re.sub(r"(?m)^state: corrected$", "state: later", raw)
    evidence_id = LOG_ID_MAP[source_name]
    return {
        "evidence_id": evidence_id,
        "state": LOG_STATE_MAP[source_name],
        "exit_code": parse_int(header.get("exit_code")),
        "timed_out": parse_bool(header.get("timed_out")),
        "runtime_seconds": parse_float(header.get("runtime_seconds")),
        "started_at": header.get("started_at"),
        "log": neutral_log,
    }, header.get("command")


def build_packet(
    row: dict[str, str], tables: dict[str, pd.DataFrame], raw_sources: list[Path], aidev_root: Path
) -> tuple[dict[str, Any], list[Path], dict[str, str]]:
    case_id = row["case_id"]
    repo = row["repo"]
    pr_number = int(row["pr_number"])
    pr_url = row["pr_url"]
    key = cache_key(repo, pr_number)
    github_dir = safe_source(aidev_root / "data" / "cache" / "github" / key, aidev_root)
    if not github_dir.is_dir():
        raise FileNotFoundError(github_dir)
    sources = list(raw_sources)
    copied: dict[str, str] = {}

    raw_pull_rows = tables["pulls"][tables["pulls"]["html_url"].str.lower() == pr_url.lower()]
    if len(raw_pull_rows) != 1:
        raise ValueError(f"Expected one raw pull row for {case_id}, found {len(raw_pull_rows)}")
    raw_pull = raw_pull_rows.iloc[0]
    pr_id = int(raw_pull["id"])

    pull_path = github_dir / "pull.json"
    pull = read_wrapper(pull_path)
    if pull is not None:
        sources.append(pull_path)
    pull = pull if isinstance(pull, dict) else {}
    base = pull.get("base") if isinstance(pull.get("base"), dict) else {}
    head = pull.get("head") if isinstance(pull.get("head"), dict) else {}
    pr = {
        "evidence_id": "PR_METADATA",
        "title": text(pull.get("title")) or text(raw_pull["title"]) or "",
        "body": text(pull.get("body")) if "body" in pull else text(raw_pull["body"]),
        "state": text(pull.get("state")) or text(raw_pull["state"]),
        "created_at": text(pull.get("created_at")) or text(raw_pull["created_at"]),
        "closed_at": text(pull.get("closed_at")) or text(raw_pull["closed_at"]),
        "merged_at": text(pull.get("merged_at")) or text(raw_pull["merged_at"]),
        "base_ref": text(base.get("ref")), "base_sha": text(base.get("sha")),
        "head_ref": text(head.get("ref")), "head_sha": text(head.get("sha")),
    }

    related = tables["related"][tables["related"]["pr_id"] == pr_id].copy()
    issue_ids = {int(value) for value in related["issue_id"].dropna().tolist()}
    issue_rows = tables["issues"][tables["issues"]["id"].isin(issue_ids)].copy()
    issue_rows = issue_rows.sort_values(["number", "id"], kind="stable")
    source_by_issue = {int(item.issue_id): text(item.source) for item in related.itertuples() if not pd.isna(item.issue_id)}
    issues = []
    for index, issue in enumerate(issue_rows.itertuples(), 1):
        issues.append({
            "evidence_id": f"ISSUE_{index:02d}", "number": int(issue.number),
            "title": text(issue.title) or "", "body": text(issue.body), "state": text(issue.state),
            "url": text(issue.html_url) or "", "link_source": source_by_issue.get(int(issue.id)),
        })

    diff_path = github_dir / "pr.diff"
    pr_diff = None
    if diff_path.is_file():
        sources.append(diff_path)
        pr_diff = {"evidence_id": "PR_DIFF", "label": "agent_pr_diff", "content": diff_path.read_text(encoding="utf-8", errors="replace")}

    review_records: list[dict[str, Any]] = []
    review_rows = tables["reviews"][tables["reviews"]["pr_id"] == pr_id].copy()
    for review in review_rows.itertuples():
        review_records.append({
            "kind": "review", "user": text(review.user), "user_type": text(review.user_type),
            "state": text(review.state), "submitted_at": text(review.submitted_at), "created_at": None,
            "body": text(review.body), "path": None, "diff_hunk": None, "commit_id": None,
        })
    api_url = f"https://api.github.com/repos/{repo}/pulls/{pr_number}".lower()
    inline_rows = tables["inline"][tables["inline"]["pull_request_url"].str.lower() == api_url].copy()
    for inline in inline_rows.itertuples():
        review_records.append({
            "kind": "inline_review_comment", "user": text(inline.user), "user_type": text(inline.user_type),
            "state": None, "submitted_at": None, "created_at": text(inline.created_at),
            "body": text(inline.body), "path": text(inline.path), "diff_hunk": text(inline.diff_hunk),
            "commit_id": text(inline.commit_id),
        })
    review_records.sort(key=lambda item: (item["submitted_at"] or item["created_at"] or "", item["kind"], item["user"] or ""))
    reviews = [dict(record, evidence_id=f"REVIEW_{index:02d}") for index, record in enumerate(review_records, 1)]

    comment_rows = tables["comments"][tables["comments"]["pr_id"] == pr_id].copy()
    comment_rows = comment_rows.sort_values(["created_at", "id"], kind="stable")
    comments = [{
        "evidence_id": f"COMMENT_{index:02d}", "user": text(comment.user), "user_type": text(comment.user_type),
        "created_at": text(comment.created_at), "body": text(comment.body),
    } for index, comment in enumerate(comment_rows.itertuples(), 1)]

    ci_records: list[dict[str, Any]] = []
    checks_path = github_dir / "check_runs.json"
    checks = read_wrapper(checks_path)
    if checks is not None:
        sources.append(checks_path)
    if isinstance(checks, dict):
        for check in checks.get("check_runs", []) or []:
            ci_records.append({
                "kind": "check_run", "name": text(check.get("name")), "status": text(check.get("status")),
                "conclusion": text(check.get("conclusion")), "description": None,
                "target_url": text(check.get("details_url")), "created_at": text(check.get("started_at")),
                "completed_at": text(check.get("completed_at")), "sha": text(check.get("head_sha")),
            })
    statuses_path = github_dir / "commit_status.json"
    statuses = read_wrapper(statuses_path)
    if statuses is not None:
        sources.append(statuses_path)
    if isinstance(statuses, dict):
        for status in statuses.get("statuses", []) or []:
            ci_records.append({
                "kind": "commit_status", "name": text(status.get("context")), "status": text(status.get("state")),
                "conclusion": text(status.get("state")), "description": text(status.get("description")),
                "target_url": text(status.get("target_url")), "created_at": text(status.get("created_at")),
                "completed_at": text(status.get("updated_at")), "sha": text(status.get("sha")) or text(statuses.get("sha")),
            })
    ci_records.sort(key=lambda item: (item["created_at"] or "", item["kind"], item["name"] or ""))
    ci = [dict(record, evidence_id=f"CI_{index:02d}") for index, record in enumerate(ci_records, 1)]

    timeline_rows = tables["timeline"][tables["timeline"]["pr_id"] == pr_id].copy()
    timeline_rows = timeline_rows.sort_values(["created_at", "event"], kind="stable")
    observed = {}
    for event in timeline_rows.itertuples():
        if text(event.commit_id) and text(event.created_at):
            observed.setdefault(text(event.commit_id), text(event.created_at))
    commit_rows = tables["commits"][tables["commits"]["pr_id"] == pr_id].copy()
    commits = []
    for index, commit in enumerate(commit_rows.itertuples(), 1):
        commits.append({
            "evidence_id": f"COMMIT_{index:02d}", "sha": text(commit.sha) or "",
            "author": text(commit.author), "committer": text(commit.committer), "message": text(commit.message),
            "observed_at": observed.get(text(commit.sha)),
        })
    timeline = [{
        "evidence_id": f"TIMELINE_{index:02d}", "event": text(event.event) or "unknown",
        "commit_id": text(event.commit_id), "created_at": text(event.created_at), "actor": text(event.actor),
        "message": text(event.message),
    } for index, event in enumerate(timeline_rows.itertuples(), 1)]

    execution_key = f"{repo.replace('/', '__')}_{pr_number}"
    execution_dir = aidev_root / "data" / "execution_logs" / execution_key
    execution_dir = safe_source(execution_dir, aidev_root)
    states = []
    command = None
    artifact_dir = REPO_ROOT / "data" / "execution_artifacts" / case_id
    for source_name in ("base", "agent", "corrected"):
        log_path = execution_dir / f"{source_name}.log"
        if log_path.is_file():
            sources.append(log_path)
            state, state_command = parse_log(log_path, source_name)
            states.append(state)
            command = command or state_command
            neutral_name = f"{LOG_STATE_MAP[source_name]}.log"
            copied[neutral_name] = state["log"]
    test_dir = safe_source(aidev_root / "data" / "execution_tests" / execution_dir.name, aidev_root)
    test_sources = []
    if test_dir.is_dir():
        files = sorted(path for path in test_dir.rglob("*") if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc")
        for index, test_path in enumerate(files, 1):
            sources.append(test_path)
            test_sources.append({
                "evidence_id": f"EXEC_TEST_{index:02d}",
                "path": test_path.relative_to(test_dir).as_posix(),
                "content": test_path.read_text(encoding="utf-8", errors="replace"),
            })
    execution = {"attempted": bool(states), "test_command": command, "states": states, "test_sources": test_sources}

    packet: dict[str, Any] = {
        "schema_version": "1.0", "case_id": case_id, "repo": repo, "pr_number": pr_number, "pr_url": pr_url,
        "pr": pr, "issues": issues, "pr_diff": pr_diff, "reviews": reviews, "comments": comments,
        "ci": ci, "commits": commits, "timeline": timeline, "later_diffs": [], "execution": execution,
        "availability": {
            "issue": "AVAILABLE" if issues else "UNAVAILABLE", "pr_diff": "AVAILABLE" if pr_diff else "UNAVAILABLE",
            "reviews": "AVAILABLE" if reviews else "UNAVAILABLE", "comments": "AVAILABLE" if comments else "UNAVAILABLE",
            "ci": "AVAILABLE" if ci else "UNAVAILABLE", "commits": "AVAILABLE" if commits else "UNAVAILABLE",
            "timeline": "AVAILABLE" if timeline else "UNAVAILABLE", "later_diff": "UNAVAILABLE",
            "execution": "AVAILABLE" if states else "UNAVAILABLE",
        },
        "evidence_index": [],
    }
    evidence_index = [index_entry("PR_METADATA", "pr", "Cached pull-request metadata")]
    for collection, category in ((issues, "issue"), (reviews, "review"), (comments, "comment"), (ci, "ci"), (commits, "commit"), (timeline, "timeline")):
        evidence_index.extend(index_entry(item["evidence_id"], category, f"Frozen {category} evidence") for item in collection)
    if pr_diff:
        evidence_index.append(index_entry("PR_DIFF", "diff", "Agent pull-request diff"))
    for state in states:
        evidence_index.append(index_entry(state["evidence_id"], "execution", f"Raw {state['state']} state execution log"))
    for test_source in test_sources:
        evidence_index.append(index_entry(test_source["evidence_id"], "execution_test", f"Frozen execution test source: {test_source['path']}"))
    packet["evidence_index"] = evidence_index
    return packet, sorted(set(sources)), copied


def builder_git_sha() -> str:
    result = subprocess.run(["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"], capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else "UNCOMMITTED"


def check_sources(aidev_root: Path) -> None:
    rows = manifest_rows()
    tables, raw_sources = load_tables(aidev_root)
    schema = load_schema(PACKET_SCHEMA_PATH)
    cache_count = 0
    matched_pull_count = 0
    execution_count = 0
    for row in rows:
        key = cache_key(row["repo"], int(row["pr_number"]))
        if (aidev_root / "data" / "cache" / "github" / key).is_dir():
            cache_count += 1
        if len(tables["pulls"][tables["pulls"]["html_url"].str.lower() == row["pr_url"].lower()]) == 1:
            matched_pull_count += 1
        execution_key = f"{row['repo'].replace('/', '__')}_{row['pr_number']}"
        if (aidev_root / "data" / "execution_logs" / execution_key).is_dir():
            execution_count += 1
        packet, sources, _ = build_packet(row, tables, raw_sources, aidev_root)
        validate_schema(packet, schema, f"dry-run packet {row['case_id']}")
        if not sources:
            raise SystemExit(f"Dry-run packet has no frozen sources: {row['case_id']}")
    if cache_count != 100 or matched_pull_count != 100:
        raise SystemExit(f"Source check failed: cache={cache_count}/100 raw_pulls={matched_pull_count}/100")
    print(f"Source check passed: manifest=100, cached GitHub directories={cache_count}, raw PR matches={matched_pull_count}, schema-valid dry-run packets=100, execution cases={execution_count}")
    print("Read-only source policy: data/raw, data/cache/github, data/execution_logs, data/execution_tests; no network or labeled processed/review sources")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build neutral frozen AIDev evidence packets from local cached artifacts")
    parser.add_argument("--aidev-root", type=Path, default=DEFAULT_AIDEV_ROOT)
    parser.add_argument("--check", action="store_true", help="Validate source readability and coverage without writing")
    args = parser.parse_args()
    aidev_root = args.aidev_root.resolve()
    if args.check:
        check_sources(aidev_root)
        return

    rows = manifest_rows(MANIFEST_PATH)
    tables, raw_sources = load_tables(aidev_root)
    schema = load_schema(PACKET_SCHEMA_PATH)
    built_at = datetime.now(timezone.utc).isoformat()
    entries = []
    PACKET_DIR.mkdir(parents=True, exist_ok=True)
    artifact_root = REPO_ROOT / "data" / "execution_artifacts"
    for row in rows:
        packet, sources, copied_logs = build_packet(row, tables, raw_sources, aidev_root)
        validate_schema(packet, schema, f"packet {row['case_id']}")
        packet_path = PACKET_DIR / f"{row['case_id']}.json"
        write_json(packet_path, packet)
        if copied_logs:
            case_artifacts = artifact_root / row["case_id"]
            case_artifacts.mkdir(parents=True, exist_ok=True)
            for filename, content in copied_logs.items():
                target = case_artifacts / filename
                target.write_text(content, encoding="utf-8", newline="\n")
        entries.append({
            "case_id": row["case_id"], "packet_path": packet_path.relative_to(REPO_ROOT).as_posix(),
            "sha256": sha256_file(packet_path),
            "source_files": [str(path.relative_to(aidev_root).as_posix()) for path in sources],
        })
    snapshot = {
        "schema_version": "1.0", "build_timestamp": built_at, "evidence_builder_git_sha": builder_git_sha(),
        "aidev_source_root": str(aidev_root), "packet_count": len(entries), "packets": entries,
    }
    write_json(SNAPSHOT_PATH, snapshot)
    print(f"Built and froze {len(entries)} packets; snapshot manifest: {SNAPSHOT_PATH}")


if __name__ == "__main__":
    main()
