# tests/test_output_validation.py
# Automated checks for src/output_validation.py (category resolution and output row rules).

import pytest

from src import output_validation
from src.output_validation import OutputError, resolve_categories, validate_row


@pytest.fixture(autouse=True)
def incoming_folder(tmp_path, monkeypatch):
    """Use a temporary data/incoming folder that holds one batch file."""
    (tmp_path / "batch_01.json").write_text("[]", encoding="utf-8")
    monkeypatch.setattr(output_validation, "INCOMING_DIR", str(tmp_path))


def good_row(**changes):
    """A valid output row (the contract's example). Change any field with keyword arguments."""
    row = {
        "comment_id": "17895695668004560",
        "media_id": "17920238422030506",
        "username": "carlos.m",
        "timestamp": "2026-12-14T11:15:00+0000",
        "comment_text": "The food was amazing, but we waited an hour to be served.",
        "primary_category": "complaint",
        "all_categories": "complaint; praise",
        "language": "en",
        "summary": "Customer loved the food but complains about a one-hour wait.",
        "booking_date_time_text": "",
        "booking_party_size_text": "",
        "llm_provider": "openai",
        "processed_at": "2026-12-16T09:02:36Z",
        "run_id": "run_2026-12-16_090236",
        "source_file": "batch_01.json",
    }
    row.update(changes)
    return row


def error_code(row):
    """Run the check and return the error code it raises."""
    with pytest.raises(OutputError) as error:
        validate_row(row)
    return error.value.code


# --- resolve_categories (business rule in code, not in the LLM) ---

def test_complaint_wins_over_praise():
    assert resolve_categories(["praise", "complaint"]) == ("complaint", "complaint; praise")


def test_booking_wins_over_everything():
    assert resolve_categories(["question", "complaint", "booking_intent"]) == (
        "booking_intent", "booking_intent; complaint; question"
    )


def test_single_category_stays_alone():
    assert resolve_categories(["spam"]) == ("spam", "spam")


# --- validate_row ---

def test_valid_row_passes():
    validate_row(good_row())  # no error means it passed


def test_empty_booking_columns_are_allowed():
    validate_row(good_row(booking_date_time_text="", booking_party_size_text=""))


def test_empty_required_column_is_rejected():
    assert error_code(good_row(summary="")) == "OUTPUT_MISSING_FIELD"


def test_category_not_in_list_is_rejected():
    assert error_code(good_row(all_categories="complaint; reservation")) == "OUTPUT_INVALID_VALUE"


def test_wrong_primary_category_is_rejected():
    # The contract's rejected example: praise chosen, but complaint has higher priority
    assert error_code(good_row(primary_category="praise")) == "OUTPUT_CATEGORY_MISMATCH"


def test_summary_longer_than_150_characters_is_rejected():
    assert error_code(good_row(summary="x" * 151)) == "OUTPUT_INVALID_VALUE"


def test_username_longer_than_30_characters_is_rejected():
    assert error_code(good_row(username="a" * 31)) == "OUTPUT_INVALID_VALUE"


def test_unknown_source_file_is_rejected():
    assert error_code(good_row(source_file="batch_99.json")) == "OUTPUT_INVALID_VALUE"