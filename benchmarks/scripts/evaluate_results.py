from __future__ import annotations

import argparse
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
BENCHMARK_ROOT = ROOT / "benchmarks"


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def check_status(result: dict) -> dict:
    return {
        check_id: {
            "status": data["status"],
            "reason": data["reason"],
            "issues": len(data["issues"]),
        }
        for check_id, data in result["checks"].items()
    }


def evaluate(result_path: Path) -> dict:
    report = load(result_path)
    split = "holdout" if "holdout" in result_path.name else "development"
    aggregate = report["aggregates"][split]
    return {
        "result_file": result_path.relative_to(ROOT).as_posix(),
        "benchmark_kind": report["benchmark_kind"],
        "split": split,
        "holdout_frozen": report["holdout_frozen"],
        "aggregate": aggregate,
        "documents": [
            {
                "document_id": result["document_id"],
                "integrity_unchanged": result["integrity"]["unchanged"],
                "extraction_error": result.get("extraction_error"),
                "total_seconds": result["timing_seconds"]["total"],
                "checks": check_status(result),
                "matches": len(result["matches"]),
                "false_positives": len(result["false_positives"]),
                "false_negatives": len(result["false_negatives"]),
            }
            for result in report["results"]
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Summarize a WordSafe benchmark result JSON.")
    parser.add_argument("result", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result_path = args.result.resolve()
    summary = evaluate(result_path)
    output = args.output.resolve() if args.output else result_path.with_name("summary_" + result_path.name)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(summary["aggregate"], indent=2))
    print(f"Wrote {output.relative_to(ROOT).as_posix()}.")


if __name__ == "__main__":
    main()
