"""Report generation utilities."""

import csv
import json
import os
from datetime import datetime
from typing import List, Optional

from .google_services import IndexStatus, SubmitResult


def write_report(
    output_dir: str,
    prefix: str,
    check_results: List[IndexStatus],
    submit_results: Optional[List[SubmitResult]] = None,
) -> str:
    """Write a CSV report and a JSON summary. Returns the output directory path."""
    os.makedirs(output_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    tag = f"{prefix}_{timestamp}"

    csv_path = os.path.join(output_dir, f"{tag}.csv")
    json_path = os.path.join(output_dir, f"{tag}.json")

    # --- CSV ---
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "url",
                "coverage_state",
                "verdict",
                "indexing_allowed",
                "page_fetch_state",
                "robots_txt_state",
                "crawled_self",
                "error",
                "checked_at",
            ]
        )
        for r in check_results:
            writer.writerow(
                [
                    r.url,
                    r.coverage_state,
                    r.verdict,
                    r.indexing_allowed,
                    r.page_fetch_state,
                    r.robots_txt_state,
                    r.crawled_self,
                    r.error,
                    r.checked_at,
                ]
            )

    # --- Categorize results ---
    def _is_indexed(state: str) -> bool:
        return "submitted and indexed" in state.lower()

    def _is_not_indexed(state: str) -> bool:
        s = state.lower()
        return ("not indexed" in s) or ("discovered" in s and "not indexed" in s)

    def _is_error(state: str) -> bool:
        s = state.lower()
        return "error" in s or "5xx" in s or "4xx" in s

    # --- JSON summary ---
    summary = {
        "timestamp": timestamp,
        "total_checked": len(check_results),
        "indexed": sum(1 for r in check_results if _is_indexed(r.coverage_state)),
        "not_indexed": sum(
            1 for r in check_results if _is_not_indexed(r.coverage_state)
        ),
        "errors": sum(1 for r in check_results if _is_error(r.coverage_state)),
        "details": [
            {
                "url": r.url,
                "coverage_state": r.coverage_state,
                "verdict": r.verdict,
                "error": r.error,
            }
            for r in check_results
        ],
    }

    if submit_results:
        summary["total_submitted"] = len(submit_results)
        summary["submit_success"] = sum(1 for s in submit_results if s.success)
        summary["submit_failed"] = sum(1 for s in submit_results if not s.success)
        summary["submit_details"] = [
            {"url": s.url, "success": s.success, "message": s.message}
            for s in submit_results
        ]

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print(f"\n📄 CSV report:  {csv_path}")
    print(f"📄 JSON summary: {json_path}")

    # Print quick summary to console
    indexed = summary["indexed"]
    not_indexed = summary["not_indexed"]
    errors = summary["errors"]
    print(
        f"\n📊 Summary: {indexed} indexed, {not_indexed} not indexed, "
        f"{errors} errors (out of {summary['total_checked']} total)"
    )

    return output_dir
