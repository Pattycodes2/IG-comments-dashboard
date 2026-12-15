# src/integration.py
# Runs the full flow. Day 2 version: no LLM yet, so the LLM fields are placeholders.

import os
import json
from datetime import datetime, timezone

from src.input_validation import load_batch, validate_batch
from src.destination_client import DestinationError, append_row, comment_id_exists

EVIDENCE_DIR = "evidence"


def save_evidence(run_id, file_name, record):
    """Add one JSON line to evidence/<run_id>/<file_name>."""
    folder = os.path.join(EVIDENCE_DIR, run_id)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, file_name)
    with open(path, "a", encoding="utf-8") as file:
        file.write(json.dumps(record, ensure_ascii=False) + "\n")


def new_run_id():
    """Make a unique run ID from the current date and time, e.g. run_2026-12-15_153212."""
    return datetime.now(timezone.utc).strftime("run_%Y-%m-%d_%H%M%S")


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
    """Validate one batch file and write its valid comments to the Google Sheet."""
    source_file = os.path.basename(input_path)
    comments = load_batch(input_path)
    valid, errors = validate_batch(comments)

    rejected = list(errors)
    written = 0

    for comment in valid:
        try:
            if comment_id_exists(comment["id"]):
                rejected.append({
                    "comment_id": comment["id"],
                    "error_code": "INPUT_DUPLICATE",
                    "message": "already in the sheet, skipped",
                })
                continue
            row = build_row(comment, run_id, source_file)
            append_row(row)
        except DestinationError as error:
            rejected.append({
                "comment_id": comment["id"],
                "stage": "destination",
                "error_code": "DEST_API_ERROR",
                "message": str(error),
            })
            continue
        save_evidence(run_id, "rows.jsonl", row)
        written += 1

    for item in rejected:
        save_evidence(run_id, "errors.jsonl", {
            "comment_id": item["comment_id"],
            "stage": item.get("stage", "input"),
            "error_code": item["error_code"],
            "message": item["message"],
            "source_file": source_file,
            "run_id": run_id,
        })

    print(f"Run {run_id} finished: {len(comments)} received, {written} written, {len(rejected)} rejected.")
    for item in rejected:
        print(f"  {item['error_code']} (comment {item['comment_id']}): {item['message']}")


if __name__ == "__main__":
    run("data/incoming/batch_01.json", new_run_id())