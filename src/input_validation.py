# src/input_validation.py
# Checks incoming comments against section 1 of contracts.md.

import json
import re
from datetime import datetime, timezone

REQUIRED_FIELDS = ["id", "text", "username", "timestamp", "media_id"]
DIGITS_ONLY = re.compile(r"^[0-9]+$")
USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9._]+$")
MAX_TEXT_LENGTH = 2200
MAX_USERNAME_LENGTH = 30


class InputError(Exception):
    """A rejection with its error code, as listed in contracts.md."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def load_batch(path):
    """Read one batch file and return its list of comments."""
    try:
        with open(path, encoding="utf-8") as file:
            data = json.load(file)
    except (OSError, json.JSONDecodeError) as error:
        raise InputError("INPUT_INVALID_FILE", f"{path} could not be read as JSON: {error}")

    if not isinstance(data, list):
        raise InputError("INPUT_INVALID_FILE", f"{path} is not a JSON array")
    return data


def check_required_fields(comment):
    """Every required field must be present and must be a string."""
    for field in REQUIRED_FIELDS:
        if field not in comment:
            raise InputError("INPUT_MISSING_FIELD", f"'{field}' is required")
        if not isinstance(comment[field], str):
            raise InputError("INPUT_INVALID_TYPE", f"'{field}' must be a string")


def check_like_count(comment):
    """Optional field: if present, it must be a whole number of 0 or more."""
    if "like_count" not in comment:
        return
    value = comment["like_count"]
    # bool is checked first, because Python treats True as the number 1
    if isinstance(value, bool) or not isinstance(value, int):
        raise InputError("INPUT_INVALID_TYPE", "'like_count' must be an integer")
    if value < 0:
        raise InputError("INPUT_INVALID_VALUE", "'like_count' cannot be negative")


def check_digits_field(comment, field):
    """The field must contain digits only."""
    if not DIGITS_ONLY.match(comment[field]):
        raise InputError("INPUT_INVALID_VALUE", f"'{field}' must contain digits only")


def check_text(comment):
    """The text cannot be empty and cannot be longer than 2,200 characters."""
    text = comment["text"].strip()
    if text == "":
        raise InputError("INPUT_INVALID_VALUE", "'text' cannot be empty")
    if len(text) > MAX_TEXT_LENGTH:
        raise InputError("INPUT_INVALID_VALUE", f"'text' is longer than {MAX_TEXT_LENGTH} characters")


def check_username(comment):
    """Max 30 characters, letters, numbers, periods and underscores only."""
    username = comment["username"]
    if username.strip() == "":
        raise InputError("INPUT_INVALID_VALUE", "'username' cannot be empty")
    if len(username) > MAX_USERNAME_LENGTH:
        raise InputError("INPUT_INVALID_VALUE", f"'username' is longer than {MAX_USERNAME_LENGTH} characters")
    if not USERNAME_PATTERN.match(username):
        raise InputError("INPUT_INVALID_VALUE", "'username' can only contain letters, numbers, periods and underscores")


def check_timestamp(comment):
    """Must look like 2026-12-14T10:30:00+0000 and cannot be in the future."""
    try:
        moment = datetime.strptime(comment["timestamp"], "%Y-%m-%dT%H:%M:%S%z")
    except ValueError:
        raise InputError("INPUT_INVALID_VALUE", "'timestamp' must look like 2026-12-14T10:30:00+0000")
    if moment > datetime.now(timezone.utc):
        raise InputError("INPUT_INVALID_VALUE", "'timestamp' cannot be in the future")


def validate_comment(comment):
    """Raise InputError if the comment breaks the input contract, otherwise return it."""
    if not isinstance(comment, dict):
        raise InputError("INPUT_INVALID_TYPE", "a comment must be a JSON object")

    check_required_fields(comment)
    check_digits_field(comment, "id")
    check_digits_field(comment, "media_id")
    check_text(comment)
    check_username(comment)
    check_timestamp(comment)
    check_like_count(comment)

    if "parent_id" in comment:
        if not isinstance(comment["parent_id"], str):
            raise InputError("INPUT_INVALID_TYPE", "'parent_id' must be a string")
        check_digits_field(comment, "parent_id")

    return comment


def validate_batch(comments):
    """Validate every comment in a batch. A bad comment never stops the others.

    Returns two lists: the valid comments, and one error entry per rejected comment.
    """
    valid = []
    errors = []
    seen_ids = set()

    for comment in comments:
        try:
            validate_comment(comment)

            comment_id = comment["id"]
            if comment_id in seen_ids:
                raise InputError("INPUT_DUPLICATE", f"comment id={comment_id} appears twice in this batch, skipped")
            seen_ids.add(comment_id)
            valid.append(comment)

        except InputError as error:
            errors.append({
                "comment_id": comment.get("id") if isinstance(comment, dict) else None,
                "error_code": error.code,
                "message": error.message,
            })

    return valid, errors