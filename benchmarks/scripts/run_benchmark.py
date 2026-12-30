from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
import time
import tracemalloc
from pathlib import Path

import pymupdf
import docx

ROOT = Path(__file__).resolve().parents[2]
BENCHMARK_ROOT = ROOT / "benchmarks"
sys.path.insert(0, str(ROOT))

from app.extract import extract  # noqa: E402
from app.checks import run_audit  # noqa: E402
from app.models import AuditOptions  # noqa: E402


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def normalized_location(issue) -> dict:
    return {
        "pdf_page": issue.pdf_page,
        "printed_page": issue.printed_page,
        "block_id": issue.block_id,
    }


def location_matches(actual, expected) -> bool:
    location = expected.get("location", {})
    if location.get("block_id") is not None:
        if actual.block_id != location["block_id"]:
            return False
    if location.get("pdf_page") is not None:
        if actual.pdf_page != location["pdf_page"]:
            return False
    if location.get("printed_page") is not None:
        if actual.printed_page != location["printed_page"]:
            return False
    return True


def run_one(entry: dict) -> dict:
    file_path = BENCHMARK_ROOT / entry["file"]
    before = digest(file_path)
    started = time.perf_counter()
    tracemalloc.start()
    extraction_error = None
    document = None
    try:
        document = extract(file_path)
        extraction_seconds = time.perf_counter() - started
        audit_started = time.perf_counter()
        audit = run_audit(document, AuditOptions(document_type=entry["document_type"]))
        audit_seconds = time.perf_counter() - audit_started
        actual_by_check = {
            check.check_id: {
                "status": check.status,
                "reason": check.reason,
                "evaluated_count": check.evaluated_count,
                "unresolved_count": check.unresolved_count,
                "scope": check.scope,
                "issues": [
                    {
                        "issue_id": issue.issue_id,
                        "rule_id": issue.rule_id,
                        "status": issue.status,
                        "severity": issue.severity,
                        "confidence": issue.confidence,
                        "message": issue.message,
                        "evidence": issue.evidence,
                        "expected": issue.expected,
                        "observed": issue.observed,
                        **normalized_location(issue),
                    }
                    for issue in check.issues
                ],
            }
            for check in audit.checks
        }
        extraction_error = None
        page_count = len(document.pages)
    except (ValueError, RuntimeError, OSError) as exc:
        extraction_seconds = time.perf_counter() - started
        audit_seconds = 0.0
        extraction_error = str(exc)
        actual_by_check = {
            f"C{index}": {
                "status": "unavailable",
                "reason": f"Extraction failed: {exc}",
                "evaluated_count": 0,
                "unresolved_count": 1,
                "scope": "No validation executed because extraction was unavailable.",
                "issues": [],
            }
            for index in range(1, 9)
        }
        page_count = None
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    total_seconds = time.perf_counter() - started
    after = digest(file_path)

    annotation_path = BENCHMARK_ROOT / entry["annotation_file"]
    annotation = json.loads(annotation_path.read_text(encoding="utf-8"))
    expected_checks = {
        check["check_id"]: {
            "applicability": check["applicability"],
            "expected_status": check["expected_status"],
            "scoreable": check["scoreable"],
        }
        for check in annotation["checks"]
    }
    matches = []
    false_positives = []
    false_negatives = []

    for check_annotation in annotation["checks"]:
        check_id = check_annotation["check_id"]
        actual_check = actual_by_check[check_id]
        actual_status = actual_check["status"]
        expected_status = check_annotation["expected_status"]
        status_correct = actual_status == expected_status

        if not check_annotation["scoreable"]:
            continue

        expected_findings = check_annotation["findings"]
        unmatched_actual = list(actual_check["issues"])
        for expected in expected_findings:
            match_index = next(
                (
                    index
                    for index, actual in enumerate(unmatched_actual)
                    if actual["rule_id"] == expected["rule_id"]
                    and location_matches(
                        type("IssueLocation", (), actual),
                        expected,
                    )
                ),
                None,
            )
            if match_index is None:
                false_negatives.append(
                    {
                        "check_id": check_id,
                        "finding_id": expected["finding_id"],
                        "rule_id": expected["rule_id"],
                        "evidence": expected["evidence_quote"],
                        "location": expected["location"],
                        "actual_status": actual_status,
                    }
                )
            else:
                actual = unmatched_actual.pop(match_index)
                matches.append(
                    {
                        "check_id": check_id,
                        "finding_id": expected["finding_id"],
                        "rule_id": expected["rule_id"],
                        "issue_id": actual["issue_id"],
                        "location": expected["location"],
                    }
                )

        for actual in unmatched_actual:
            false_positives.append(
                {
                    "check_id": check_id,
                    "rule_id": actual["rule_id"],
                    "issue_id": actual["issue_id"],
                    "message": actual["message"],
                    "evidence": actual["evidence"],
                    "location": {
                        "pdf_page": actual["pdf_page"],
                        "printed_page": actual["printed_page"],
                        "block_id": actual["block_id"],
                    },
                }
            )

    return {
        "document_id": entry["document_id"],
        "split": entry["split"],
        "document_type": entry["document_type"],
        "file_format": entry["file_format"],
        "annotation_status": entry["annotation_status"],
        "checks": actual_by_check,
        "expected_checks": expected_checks,
        "matches": matches,
        "false_positives": false_positives,
        "false_negatives": false_negatives,
        "integrity": {
            "sha256_before": before,
            "sha256_after": after,
            "unchanged": before == after,
        },
        "extraction_error": extraction_error,
        "timing_seconds": {
            "extraction": round(extraction_seconds, 6),
            "audit": round(audit_seconds, 6),
            "total": round(total_seconds, 6),
        },
        "tracemalloc_peak_bytes": peak_bytes,
        "page_count": page_count,
    }


def aggregate(results: list[dict], split: str) -> dict:
    per_check = {}
    by_check = {}
    for check_id in (f"C{index}" for index in range(1, 9)):
        tp = sum(
            1 for result in results
            if result["split"] == split
            and sum(match["check_id"] == check_id for match in result["matches"])
        )
        fp = sum(
            sum(item["check_id"] == check_id for item in result["false_positives"])
            for result in results
            if result["split"] == split
        )
        fn = sum(
            sum(item["check_id"] == check_id for item in result["false_negatives"])
            for result in results
            if result["split"] == split
        )
        precision = tp / (tp + fp) if tp + fp else None
        recall = tp / (tp + fn) if tp + fn else None
        f1 = (
            2 * precision * recall / (precision + recall)
            if precision is not None and recall is not None and precision + recall > 0
            else None
        )
        applicable_results = [
            result for result in results
            if result["split"] == split
            and result["expected_checks"].get(check_id, {}).get("applicability") == "applicable"
        ]
        execution_counts = {
            status: sum(
                result["checks"][check_id]["status"] == status
                for result in applicable_results
            )
            for status in ("passed", "findings", "partial", "unavailable", "failed", "not_applicable")
        }
        fully_evaluated = execution_counts["passed"] + execution_counts["findings"]
        by_check[check_id] = {
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "coverage": {
                "applicable_documents": len(applicable_results),
                "fully_evaluated_documents": fully_evaluated,
                "fraction": fully_evaluated / len(applicable_results) if applicable_results else None,
                "execution_status_counts": execution_counts,
            },
        }
    micro_tp = sum(value["tp"] for value in by_check.values())
    micro_fp = sum(value["fp"] for value in by_check.values())
    micro_fn = sum(value["fn"] for value in by_check.values())
    micro_precision = micro_tp / (micro_tp + micro_fp) if micro_tp + micro_fp else None
    micro_recall = micro_tp / (micro_tp + micro_fn) if micro_tp + micro_fn else None
    micro_f1 = (
        2 * micro_precision * micro_recall / (micro_precision + micro_recall)
        if micro_precision is not None and micro_recall is not None and micro_precision + micro_recall > 0
        else None
    )
    defined_checks = [
        value for value in by_check.values()
        if value["precision"] is not None
        and value["recall"] is not None
        and value["f1"] is not None
    ]
    split_results = [result for result in results if result["split"] == split]
    return {
        "documents": len(split_results),
        "per_check": by_check,
        "micro": {
            "tp": micro_tp,
            "fp": micro_fp,
            "fn": micro_fn,
            "precision": micro_precision,
            "recall": micro_recall,
            "f1": micro_f1,
        },
        "macro": {
            "checks_with_defined_metrics": len(defined_checks),
            "precision": (
                sum(value["precision"] for value in defined_checks) / len(defined_checks)
                if defined_checks else None
            ),
            "recall": (
                sum(value["recall"] for value in defined_checks) / len(defined_checks)
                if defined_checks else None
            ),
            "f1": (
                sum(value["f1"] for value in defined_checks) / len(defined_checks)
                if defined_checks else None
            ),
        },
        "integrity_failures": sum(
            not result["integrity"]["unchanged"] for result in split_results
        ),
        "median_total_seconds": sorted(
            result["timing_seconds"]["total"] for result in split_results
        )[len(split_results) // 2] if split_results else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the WordSafe synthetic benchmark.")
    parser.add_argument("--split", choices=["development", "holdout", "all"], default="development")
    parser.add_argument("--freeze-holdout", action="store_true")
    args = parser.parse_args()

    manifest = json.loads(
        (BENCHMARK_ROOT / "manifest.json").read_text(encoding="utf-8")
    )
    entries = manifest["documents"]
    if args.split != "all":
        entries = [entry for entry in entries if entry["split"] == args.split]
    results = [run_one(entry) for entry in entries]
    splits = ["development", "holdout"] if args.split == "all" else [args.split]
    report = {
        "schema_version": "1.0",
        "benchmark_kind": "synthetic_only",
        "holdout_frozen": args.freeze_holdout,
        "environment": {
            "platform": platform.platform(),
            "python": sys.version,
            "pymupdf": getattr(pymupdf, "version", None),
            "python_docx": getattr(docx, "__version__", None),
        },
        "results": results,
        "aggregates": {
            split: aggregate(results, split) for split in splits
        },
    }
    output_name = (
        "holdout_results.json"
        if args.split == "holdout"
        else f"{args.split}_results.json"
    )
    output = BENCHMARK_ROOT / "results" / output_name
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        f"Ran {len(results)} synthetic fixtures ({args.split}); "
        f"wrote {output.relative_to(ROOT).as_posix()}."
    )


if __name__ == "__main__":
    main()
