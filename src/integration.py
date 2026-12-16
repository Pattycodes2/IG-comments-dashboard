# src/integration.py
# Runs the full flow: input checks -> LLM -> output checks -> Google Sheets -> evidence.
#
# Run it with:
#   python -m src.integration                              (uses batch_01.json)
#   python -m src.integration data/incoming/batch_02.json  (any other batch file)

import os
import sys
import json
from datetime import datetime, timezone

from src.input_validation import InputError, load_batch, validate_batch
from src.llm_transform import LLMError, transform_comment
from src.output_validation import OutputError, resolve_categories, validate_row
from src.destination_client import DestinationError, append_row, comment_id_exists

EVIDENCE_DIR = "evidence"
DEFAULT_BATCH = os.path.join("data", "incoming", "batch_01.json")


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


def error_entry(comment_id, stage, code, message):
    """One rejected comment, in the shape used by errors.jsonl."""
    return {"comment_id": comment_id, "stage": stage, "error_code": code, "message": message}


def save_error(run_id, source_file, item):
    """Save one rejection to errors.jsonl, in the format from contracts.md section 4."""
    save_evidence(run_id, "errors.jsonl", {
        "comment_id": item["comment_id"],
        "stage": item.get("stage", "input"),
        "error_code": item["error_code"],
        "message": item["message"],
        "source_file": source_file,
        "run_id": run_id,
    })


def save_llm_responses(run_id, comment_id, raw_answers):
    """Save every raw LLM answer for one comment, including rejected ones."""
    for attempt, raw in enumerate(raw_answers, start=1):
        save_evidence(run_id, "llm_responses.jsonl", {
            "comment_id": comment_id,
            "attempt": attempt,
            "raw_response": raw,
        })


def build_row(comment, answer, run_id, source_file):
    """Join the input fields (kept by code) with the checked LLM answer."""
    primary_category, all_categories = resolve_categories(answer["categories"])
    return {
        "comment_id": comment["id"],
        "media_id": comment["media_id"],
        "username": comment["username"],
        "timestamp": comment["timestamp"],
        "comment_text": comment["text"],
        "primary_category": primary_category,
        "all_categories": all_categories,
        "language": answer["language"],
        "summary": answer["summary"],
        # null becomes an empty cell, never the word "None"
        "booking_date_time_text": answer["booking_date_time_text"] or "",
        "booking_party_size_text": answer["booking_party_size_text"] or "",
        "llm_provider": "openai",
        "processed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "run_id": run_id,
        "source_file": source_file,
    }


def process_comment(comment, run_id, source_file):
    """Send one valid comment through the LLM and the checks, then write it to the sheet."""
    comment_id = comment["id"]

    # Only the text goes to the LLM (data minimization)
    save_evidence(run_id, "requests.jsonl", {"comment_id": comment_id, "text": comment["text"]})
    try:
        answer, raw_answers = transform_comment(comment["text"])
    except LLMError as error:
        save_llm_responses(run_id, comment_id, getattr(error, "raw_answers", []))
        raise
    save_llm_responses(run_id, comment_id, raw_answers)

    row = build_row(comment, answer, run_id, source_file)
    validate_row(row)
    append_row(row)
    save_evidence(run_id, "rows.jsonl", row)


def run(input_path, run_id):
    """Validate one batch file and write its valid comments to the Google Sheet."""
    source_file = os.path.basename(input_path)

    # A broken file stops this run, but it is logged and explained, never a crash
    try:
        comments = load_batch(input_path)
    except InputError as error:
        save_error(run_id, source_file, error_entry(None, "input", error.code, error.message))
        print(f"Run {run_id} stopped: {error.code}: {error.message} (see errors.jsonl)")
        return

    valid, errors = validate_batch(comments)
    rejected = list(errors)
    written = 0

    for comment in valid:
        comment_id = comment["id"]
        try:
            # Check duplicates BEFORE the LLM, so we never pay for a comment we skip
            if comment_id_exists(comment_id):
                rejected.append(error_entry(
                    comment_id, "input", "INPUT_DUPLICATE", "already in the sheet, skipped"
                ))
                continue
            process_comment(comment, run_id, source_file)
            written += 1
        except LLMError as error:
            rejected.append(error_entry(comment_id, "llm", error.code, error.message))
        except OutputError as error:
            rejected.append(error_entry(comment_id, "output", error.code, error.message))
        except DestinationError as error:
            rejected.append(error_entry(comment_id, "destination", "DEST_API_ERROR", str(error)))

    for item in rejected:
        save_error(run_id, source_file, item)

    note = " (see errors.jsonl)" if rejected else ""
    print(f"Run {run_id} finished: {len(comments)} received, {written} written, "
          f"{len(rejected)} rejected.{note}")
    for item in rejected:
        print(f"  {item['error_code']} (comment {item['comment_id']}): {item['message']}")


if __name__ == "__main__":
    input_path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_BATCH
    run(input_path, new_run_id())