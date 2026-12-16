# tests/test_destination_client.py
# Automated checks for src/destination_client.py.
# A fake worksheet replaces Google Sheets, so these tests never touch the real sheet.

import pytest

from src import destination_client
from src.destination_client import (
    COLUMNS,
    DestinationError,
    append_row,
    check_connection,
    comment_id_exists,
)


class FakeWorksheet:
    """Keeps rows in memory and supports the calls the client uses."""

    def __init__(self, rows=None):
        self.rows = [list(row) for row in (rows or [])]

    def col_values(self, column):
        return [row[column - 1] for row in self.rows if len(row) >= column]

    def row_values(self, row):
        return list(self.rows[row - 1]) if len(self.rows) >= row else []

    def append_row(self, values, value_input_option=None):
        self.rows.append(list(values))

    def find(self, value, in_column=1):
        for index, row in enumerate(self.rows, start=1):
            if len(row) >= in_column and row[in_column - 1] == value:
                return FakeCell(index)
        return None

    def delete_rows(self, row_index):
        del self.rows[row_index - 1]


class FakeCell:
    def __init__(self, row):
        self.row = row


@pytest.fixture
def sheet(monkeypatch):
    """Replace the real worksheet with an empty fake one."""
    fake = FakeWorksheet()
    monkeypatch.setattr(destination_client, "_get_worksheet", lambda: fake)
    return fake


@pytest.fixture
def sheet_with_header(sheet):
    sheet.rows.append(list(COLUMNS))
    return sheet


def good_row(**changes):
    """A complete output row. Change any field with keyword arguments."""
    row = {column: f"value_{column}" for column in COLUMNS}
    row["comment_id"] = "17895695668004550"
    row.update(changes)
    return row


def test_append_row_writes_columns_in_contract_order(sheet_with_header):
    row = good_row()
    append_row(row)
    assert sheet_with_header.rows[-1] == [row[column] for column in COLUMNS]
    assert sheet_with_header.rows[-1][0] == "17895695668004550"


def test_append_row_fills_missing_fields_with_empty_text(sheet_with_header):
    row = good_row()
    del row["summary"]
    append_row(row)
    assert sheet_with_header.rows[-1][COLUMNS.index("summary")] == ""


def test_comment_id_exists_finds_saved_comment(sheet_with_header):
    append_row(good_row(comment_id="111"))
    assert comment_id_exists("111") is True


def test_comment_id_exists_is_false_for_new_comment(sheet_with_header):
    append_row(good_row(comment_id="111"))
    assert comment_id_exists("222") is False


def test_comment_id_exists_is_false_on_empty_sheet(sheet):
    assert comment_id_exists("111") is False


def test_check_connection_passes_with_correct_header(sheet_with_header):
    message = check_connection()
    assert message.startswith("Connection OK")


def test_check_connection_removes_its_test_row(sheet_with_header):
    check_connection()
    assert sheet_with_header.rows == [list(COLUMNS)]


def test_check_connection_rejects_wrong_header(sheet):
    sheet.rows.append(["comment_id", "wrong_name"])
    with pytest.raises(DestinationError, match="15 expected column names"):
        check_connection()


def test_missing_env_variables_raise_clear_error(monkeypatch):
    monkeypatch.setattr(destination_client, "load_dotenv", lambda: None)
    monkeypatch.delenv("GOOGLE_SERVICE_ACCOUNT_FILE", raising=False)
    monkeypatch.delenv("GOOGLE_SHEET_ID", raising=False)
    with pytest.raises(DestinationError, match="not set"):
        comment_id_exists("111")


def test_failed_open_raises_error_without_secret_details(monkeypatch):
    monkeypatch.setattr(destination_client, "load_dotenv", lambda: None)
    monkeypatch.setenv("GOOGLE_SERVICE_ACCOUNT_FILE", "missing-key.json")
    monkeypatch.setenv("GOOGLE_SHEET_ID", "secret-sheet-id")
    with pytest.raises(DestinationError) as error:
        comment_id_exists("111")
    message = str(error.value)
    assert "Could not open the Google Sheet" in message
    assert "secret-sheet-id" not in message
    assert "missing-key.json" not in message


# --- Retry tests (DEST_API_ERROR) ---

from src.destination_client import _with_retry


@pytest.fixture
def no_wait(monkeypatch):
    """Skip the real waiting, so the tests run fast."""
    monkeypatch.setattr(destination_client.time, "sleep", lambda seconds: None)


def make_flaky_action(failures, error=None):
    """A fake job that fails a set number of times, then returns 'ok'."""
    error = error or OSError("network down")
    calls = {"count": 0}

    def action():
        calls["count"] += 1
        if calls["count"] <= failures:
            raise error
        return "ok"

    return action, calls


def test_retry_succeeds_after_temporary_errors(no_wait):
    action, calls = make_flaky_action(failures=2)
    assert _with_retry(action) == "ok"
    assert calls["count"] == 3


def test_retry_gives_up_after_three_retries(no_wait):
    action, calls = make_flaky_action(failures=10)
    with pytest.raises(DestinationError, match="DEST_API_ERROR"):
        _with_retry(action)
    assert calls["count"] == 4


def test_wrong_data_error_is_not_retried(no_wait):
    action, calls = make_flaky_action(failures=10, error=ValueError("bad data"))
    with pytest.raises(ValueError):
        _with_retry(action)
    assert calls["count"] == 1

def test_sheet_is_opened_only_once_per_run(monkeypatch):
    monkeypatch.setattr(destination_client, "load_dotenv", lambda: None)
    monkeypatch.setenv("GOOGLE_SERVICE_ACCOUNT_FILE", "key.json")
    monkeypatch.setenv("GOOGLE_SHEET_ID", "sheet-id")
    monkeypatch.setattr(destination_client, "_worksheet", None)
    calls = {"count": 0}

    class FakeClient:
        def open_by_key(self, key):
            return self

        def worksheet(self, name):
            return FakeWorksheet([list(COLUMNS)])

    def fake_service_account(filename):
        calls["count"] += 1
        return FakeClient()

    monkeypatch.setattr(destination_client.gspread, "service_account", fake_service_account)
    comment_id_exists("111")
    comment_id_exists("222")
    assert calls["count"] == 1