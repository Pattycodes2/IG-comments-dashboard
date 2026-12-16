# tests/test_integration.py
# Checks for src/integration.py that need no OpenAI and no Google Sheets.

import json

from src import integration


def read_errors(evidence_dir, run_id):
    """Read every line of errors.jsonl for one run."""
    path = evidence_dir / run_id / "errors.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_file_that_is_not_json_is_logged_not_crashed(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(integration, "EVIDENCE_DIR", str(tmp_path / "evidence"))
    bad_file = tmp_path / "broken.json"
    bad_file.write_text("{ this is not json", encoding="utf-8")

    integration.run(str(bad_file), "run_test")

    errors = read_errors(tmp_path / "evidence", "run_test")
    assert errors[0]["error_code"] == "INPUT_INVALID_FILE"
    assert errors[0]["comment_id"] is None
    assert "stopped: INPUT_INVALID_FILE" in capsys.readouterr().out


def test_file_that_is_not_a_list_is_logged(tmp_path, monkeypatch):
    monkeypatch.setattr(integration, "EVIDENCE_DIR", str(tmp_path / "evidence"))
    bad_file = tmp_path / "object.json"
    bad_file.write_text('{"id": "123"}', encoding="utf-8")

    integration.run(str(bad_file), "run_test")

    errors = read_errors(tmp_path / "evidence", "run_test")
    assert errors[0]["error_code"] == "INPUT_INVALID_FILE"
    assert "not a JSON array" in errors[0]["message"]