# src/destination_client.py
# Destination for valid rows. This is a safe mock: it writes to a local CSV file
# instead of Google Sheets. The real Google client will use the same functions.

import csv
import os

MOCK_SHEET_FILE = os.path.join("evidence", "mock_sheet.csv")

# The 15 output columns from section 3 of contracts.md, in order (A to O)
COLUMNS = [
    "comment_id", "media_id", "username", "timestamp", "comment_text",
    "primary_category", "all_categories", "language", "summary",
    "booking_date_time_text", "booking_party_size_text", "llm_provider",
    "processed_at", "run_id", "source_file",
]


def comment_id_exists(comment_id):
    """True if this comment_id is already in the mock sheet."""
    if not os.path.exists(MOCK_SHEET_FILE):
        return False
    with open(MOCK_SHEET_FILE, encoding="utf-8", newline="") as file:
        return any(row["comment_id"] == comment_id for row in csv.DictReader(file))


def append_row(row):
    """Add one row at the bottom of the mock sheet. The header is written once."""
    file_is_new = not os.path.exists(MOCK_SHEET_FILE)
    with open(MOCK_SHEET_FILE, "a", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=COLUMNS)
        if file_is_new:
            writer.writeheader()
        writer.writerow(row)