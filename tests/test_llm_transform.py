# tests/test_llm_transform.py
# Automated checks for src/llm_transform.py.
# No real OpenAI calls: answers are written by hand, and call_llm is replaced by a fake.

import json

import pytest
from openai import OpenAIError

from src import llm_transform
from src.llm_transform import LLMError, transform_comment, validate_llm_response

COMMENT = "Do you have a table for 4 this Saturday at 9 pm? We are two adults and two kids."


def good_answer(**changes):
    """A valid LLM answer as a dict. Change any field with keyword arguments."""
    answer = {
        "categories": ["booking_intent"],
        "language": "en",
        "summary": "Customer asks for a table for 4 this Saturday at 9 pm.",
        "booking_date_time_text": "this Saturday at 9 pm",
        "booking_party_size_text": "table for 4",
    }
    answer.update(changes)
    return answer


def error_code(answer, text=COMMENT):
    """Run the check and return the error code it raises."""
    raw = answer if isinstance(answer, str) else json.dumps(answer)
    with pytest.raises(LLMError) as error:
        validate_llm_response(raw, text)
    return error.value.code


# --- validate_llm_response ---

def test_valid_answer_passes():
    result = validate_llm_response(json.dumps(good_answer()), COMMENT)
    assert result["categories"] == ["booking_intent"]


def test_text_that_is_not_json_is_rejected():
    assert error_code("Sure! Here is the JSON you asked for") == "LLM_INVALID_JSON"


def test_json_that_is_not_an_object_is_rejected():
    assert error_code("[1, 2, 3]") == "LLM_INVALID_JSON"


def test_missing_field_is_rejected():
    answer = good_answer()
    del answer["summary"]
    assert error_code(answer) == "LLM_MISSING_FIELD"


def test_extra_field_is_rejected():
    assert error_code(good_answer(primary_category="booking_intent")) == "LLM_INVALID_VALUE"


def test_category_not_in_list_is_rejected():
    assert error_code(good_answer(categories=["reservation"])) == "LLM_INVALID_VALUE"


def test_repeated_category_is_rejected():
    assert error_code(good_answer(categories=["booking_intent", "booking_intent"])) == "LLM_INVALID_VALUE"


def test_spam_with_other_categories_is_rejected():
    answer = good_answer(categories=["spam", "praise"],
                         booking_date_time_text=None, booking_party_size_text=None)
    assert error_code(answer) == "LLM_INVALID_VALUE"


def test_language_name_instead_of_code_is_rejected():
    assert error_code(good_answer(language="English")) == "LLM_INVALID_VALUE"


def test_summary_longer_than_150_characters_is_rejected():
    assert error_code(good_answer(summary="x" * 151)) == "LLM_INVALID_VALUE"


def test_booking_text_without_booking_intent_is_rejected():
    assert error_code(good_answer(categories=["question"])) == "LLM_INVALID_VALUE"


def test_invented_date_is_rejected_as_hallucination():
    assert error_code(good_answer(booking_date_time_text="2026-12-19 21:00")) == "LLM_HALLUCINATED_TEXT"


# --- transform_comment (retry once, OpenAI failure) ---

def fake_llm(monkeypatch, replies):
    """Replace call_llm with a fake that gives these replies, one per call."""
    replies = iter(replies)

    def fake_call(text):
        reply = next(replies)
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(llm_transform, "call_llm", fake_call)


def test_invalid_first_answer_is_fixed_by_one_retry(monkeypatch):
    fake_llm(monkeypatch, ["not json", json.dumps(good_answer())])
    answer, raw_answers = transform_comment(COMMENT)
    assert answer["categories"] == ["booking_intent"]
    assert len(raw_answers) == 2


def test_two_invalid_answers_reject_the_comment(monkeypatch):
    fake_llm(monkeypatch, ["not json", "still not json"])
    with pytest.raises(LLMError) as error:
        transform_comment(COMMENT)
    assert error.value.code == "LLM_INVALID_JSON"
    assert len(error.value.raw_answers) == 2


def test_openai_failure_becomes_llm_api_error(monkeypatch):
    fake_llm(monkeypatch, [OpenAIError("service unavailable")])
    with pytest.raises(LLMError) as error:
        transform_comment(COMMENT)
    assert error.value.code == "LLM_API_ERROR"