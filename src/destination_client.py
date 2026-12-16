# src/destination_client.py
# Destination for valid rows: the "comments" tab of a Google Sheet.
# Settings come from environment variables (see .env.example), never from code.
#
# Run this file on its own to check the connection:
#   python -m src.destination_client

import os
import time

import gspread
from gspread.exceptions import APIError
from dotenv import load_dotenv

SHEET_TAB = "comments"

MAX_RETRIES = 3
WAIT_SECONDS = 2

# Temporary problems worth a retry: Google API errors (such as quota limits)
# and network errors (OSError covers lost connections and timeouts)
TEMPORARY_ERRORS = (APIError, OSError)

# The 15 output columns from section 3 of contracts.md, in order (A to O)
COLUMNS = [
    "comment_id", "media_id", "username", "timestamp", "comment_text",
    "primary_category", "all_categories", "language", "summary",
    "booking_date_time_text", "booking_party_size_text", "llm_provider",
    "processed_at", "run_id", "source_file",
]

# The opened worksheet is kept here, so the sheet is opened only once per run.
# Opening it for every comment used up Google's per-minute request quota.
_worksheet = None


class DestinationError(Exception):
    """Raised when Google Sheets cannot be reached or written to."""


def _with_retry(action):
    """Run one Google Sheets action. On a temporary error, wait and try again."""
    for attempt in range(1 + MAX_RETRIES):
        try:
            return action()
        except TEMPORARY_ERRORS as error:
            if attempt == MAX_RETRIES:
                raise DestinationError(
                    f"DEST_API_ERROR: Google Sheets failed after {MAX_RETRIES} retries "
                    f"({type(error).__name__})"
                ) from error
            time.sleep(WAIT_SECONDS * (attempt + 1))


def _get_worksheet():
    """Open the comments tab once and reuse it. Secret values are never printed."""
    global _worksheet
    if _worksheet is not None:
        return _worksheet

    load_dotenv()
    service_file = os.environ.get("GOOGLE_SERVICE_ACCOUNT_FILE")
    sheet_id = os.environ.get("GOOGLE_SHEET_ID")
    if not service_file or not sheet_id:
        raise DestinationError(
            "GOOGLE_SERVICE_ACCOUNT_FILE or GOOGLE_SHEET_ID is not set"
        )

    # Only the error type is shown, so no key or sheet ID is printed
    try:
        client = gspread.service_account(filename=service_file)
    except Exception as error:
        raise DestinationError(
            f"Could not open the Google Sheet ({type(error).__name__})"
        ) from error
    try:
        _worksheet = _with_retry(lambda: client.open_by_key(sheet_id).worksheet(SHEET_TAB))
    except DestinationError:
        raise
    except Exception as error:
        raise DestinationError(
            f"Could not open the Google Sheet ({type(error).__name__})"
        ) from error
    return _worksheet


def comment_id_exists(comment_id):
    """True if this comment_id is already in column A of the sheet."""
    worksheet = _get_worksheet()
    ids = _with_retry(lambda: worksheet.col_values(1))
    return comment_id in ids


def append_row(row):
    """Add one row at the bottom of the comments tab, in the 15-column order."""
    values = [str(row.get(column, "")) for column in COLUMNS]
    worksheet = _get_worksheet()
    # RAW stops Google Sheets from reading text such as "=..." as a formula
    # Known limit: if Google saves the row but its answer is lost, the retry can write it twice. See "Known limits" in contracts.md.
    _with_retry(lambda: worksheet.append_row(values, value_input_option="RAW"))


def check_connection():
    """Write one test row, read it back, then delete it. Returns a message."""
    worksheet = _get_worksheet()

    header = worksheet.row_values(1)
    if header != COLUMNS:
        raise DestinationError(
            "Row 1 of the comments tab does not match the 15 expected column names"
        )

    test_id = f"CONNECTION_CHECK_{int(time.time())}"
    test_row = {column: "" for column in COLUMNS}
    test_row["comment_id"] = test_id
    worksheet.append_row(
        [test_row[column] for column in COLUMNS], value_input_option="RAW"
    )
    try:
        if test_id not in worksheet.col_values(1):
            raise DestinationError("Test row was written but could not be read back")
    finally:
        # Always remove the test row, even if the read-back failed
        cell = worksheet.find(test_id, in_column=1)
        if cell is not None:
            worksheet.delete_rows(cell.row)

    return "Connection OK: wrote, read back and removed one test row"


if __name__ == "__main__":
    try:
        print(check_connection())
    except DestinationError as error:
        print(f"Connection check failed: {error}")