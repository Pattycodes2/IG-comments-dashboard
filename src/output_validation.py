# src/output_validation.py
# Category resolution and output row checks (contracts.md section 3).

import os

from src.destination_client import COLUMNS

# Highest priority first (contracts.md section 2, "Category resolution")
CATEGORY_PRIORITY = ["booking_intent", "complaint", "question", "praise", "other", "spam"]
OPTIONAL_COLUMNS = {"booking_date_time_text", "booking_party_size_text"}
MAX_SUMMARY_LENGTH = 150
MAX_USERNAME_LENGTH = 30
INCOMING_DIR = os.path.join("data", "incoming")


class OutputError(Exception):
    """Raised when an output row breaks the output contract."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def resolve_categories(categories):
    """Sort the categories by priority. Return (primary_category, all_categories text)."""
    ordered = sorted(categories, key=CATEGORY_PRIORITY.index)
    return ordered[0], "; ".join(ordered)


def validate_row(row):
    """Check one output row before it is written. Raise OutputError if it breaks a rule."""
    # 1. Every column has a value (only the two booking columns may be empty)
    for column in COLUMNS:
        if column in OPTIONAL_COLUMNS:
            continue
        value = row.get(column)
        if value is None or str(value).strip() == "":
            raise OutputError("OUTPUT_MISSING_FIELD", f"column '{column}' is empty")

    # 2. Only allowed categories
    all_categories = row["all_categories"].split("; ")
    for category in all_categories + [row["primary_category"]]:
        if category not in CATEGORY_PRIORITY:
            raise OutputError("OUTPUT_INVALID_VALUE", f"category not allowed: {category}")

    # 3. The primary category is the highest-priority one
    expected = min(all_categories, key=CATEGORY_PRIORITY.index)
    if row["primary_category"] != expected:
        raise OutputError(
            "OUTPUT_CATEGORY_MISMATCH",
            f"primary_category is '{row['primary_category']}' but should be '{expected}'",
        )

    # 4. Length limits
    if len(row["summary"]) > MAX_SUMMARY_LENGTH:
        raise OutputError("OUTPUT_INVALID_VALUE", "summary is longer than 150 characters")
    if len(row["username"]) > MAX_USERNAME_LENGTH:
        raise OutputError("OUTPUT_INVALID_VALUE", "username is longer than 30 characters")

    # 5. The source file really exists
    if not os.path.isfile(os.path.join(INCOMING_DIR, row["source_file"])):
        raise OutputError("OUTPUT_INVALID_VALUE", f"source file not found: {row['source_file']}")