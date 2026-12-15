# src/integration.py
# Runs the full flow. Day 2 version: no LLM yet, so the LLM fields are placeholders.

import os
from datetime import datetime, timezone

from src.input_validation import load_batch, validate_batch
from src.destination_client import append_row, comment_id_exists


def build_row(comment, run_id, source_file):
    """Build one output row. The LLM fields are placeholders until Day 3."""
    return {
        "comment_id": comment["id"],
        "media_id": comment["media_id"],
        "username": comment["username"],
        "timestamp": comment["timestamp"],
        "comment_text": comment["text"],
        "primary_category": "placeholder",
        "all_categories": "placeholder",
        "language": "unknown",
        "summary": "placeholder (no LLM yet)",
        "booking_date_time_text": "",
        "booking_party_size_text": "",
        "llm_provider": "none",
        "processed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "run_id": run_id,
        "source_file": source_file,
    }


def run(input_path, run_id):
    """Validate one batch file and write its valid comments to the mock sheet."""
    source_file = os.path.basename(input_path)
    comments = load_batch(input_path)
    valid, errors = validate_batch(comments)

    rejected = list(errors)
    written = 0

    for comment in valid:
        if comment_id_exists(comment["id"]):
            rejected.append({
                "comment_id": comment["id"],
                "error_code": "INPUT_DUPLICATE",
                "message": "already in the sheet, skipped",
            })
            continue
        append_row(build_row(comment, run_id, source_file))
        written += 1

    print(f"Run {run_id} finished: {len(comments)} received, {written} written, {len(rejected)} rejected.")
    for item in rejected:
        print(f"  {item['error_code']} (comment {item['comment_id']}): {item['message']}")


if __name__ == "__main__":
    run("data/incoming/batch_01.json", "run_test_001")