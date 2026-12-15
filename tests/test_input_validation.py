# tests/test_input_validation.py
# Automated checks for src/input_validation.py (contracts.md, section 1).

from pathlib import Path

import pytest

from src.input_validation import InputError, load_batch, validate_batch, validate_comment

SAMPLE_BATCH = Path(__file__).resolve().parent.parent / "data" / "incoming" / "batch_01.json"


def good_comment(**changes):
    """A valid comment. Change any field with keyword arguments."""
    comment = {
        "id": "17895695668004550",
        "text": "Do you have a table for 4?",
        "username": "laura_foodie",
        "timestamp": "2026-12-14T10:30:00+0000",
        "media_id": "17920238422030506",
        "like_count": 2,
    }
    comment.update(changes)
    return comment


def test_valid_comment_passes():
    assert validate_comment(good_comment()) == good_comment()


def test_missing_text_is_rejected():
    comment = good_comment()
    del comment["text"]
    with pytest.raises(InputError) as error:
        validate_comment(comment)
    assert error.value.code == "INPUT_MISSING_FIELD"


def test_boolean_like_count_is_rejected():
    with pytest.raises(InputError) as error:
        validate_comment(good_comment(like_count=True))
    assert error.value.code == "INPUT_INVALID_TYPE"


def test_empty_text_is_rejected():
    with pytest.raises(InputError) as error:
        validate_comment(good_comment(text="   "))
    assert error.value.code == "INPUT_INVALID_VALUE"


def test_future_timestamp_is_rejected():
    with pytest.raises(InputError) as error:
        validate_comment(good_comment(timestamp="2099-01-01T10:00:00+0000"))
    assert error.value.code == "INPUT_INVALID_VALUE"


def test_duplicate_in_batch_is_skipped():
    valid, errors = validate_batch([good_comment(), good_comment()])
    assert len(valid) == 1
    assert errors[0]["error_code"] == "INPUT_DUPLICATE"


def test_bad_comment_does_not_stop_the_batch():
    valid, errors = validate_batch([good_comment(like_count=True), good_comment(id="2")])
    assert len(valid) == 1
    assert errors[0]["error_code"] == "INPUT_INVALID_TYPE"


def test_sample_batch_file_is_valid():
    valid, errors = validate_batch(load_batch(SAMPLE_BATCH))
    assert len(valid) == 5
    assert errors == []