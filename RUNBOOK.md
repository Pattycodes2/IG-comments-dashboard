# Runbook: commands to run and reproduce the project

All commands are for **Windows PowerShell**, run from the project folder.
For a first-time setup with explanations, see [Setup and run](README.md#setup-and-run).

---

## 1. Every time you open a new terminal

```
cd <path-to>\IG_comments_dashboard
.venv\Scripts\Activate.ps1
```
You should see `(.venv)` at the start of the line.

---

## 2. Health check (before any demo)

```
python -m pytest tests/ -q
```
Expected: `50 passed`. These tests are free: no OpenAI or Google calls.

```
python -m src.destination_client
```
Expected: `Connection OK: wrote, read back and removed one test row`.

---

## 3. Live demo: end-to-end run

**Important:** comments that are already in the sheet are skipped as duplicates.
`batch_01`, `batch_02` and `batch_03_invalid` have already been written, so use a
file with new comment IDs for the live run: `data/incoming/batch_04_demo.json`.

### 3.1 Happy path
```
python -m src.integration data/incoming/batch_04_demo.json
```
Expected: `4 received, 4 written, 0 rejected.`
Then show the new rows in the Google Sheet then open the "Dashboard" tab: the numbers and charts update straight away.

### 3.2 Show the evidence of that run
```
Get-ChildItem evidence | Sort-Object LastWriteTime | Select-Object -Last 1
```
This shows the newest run folder. Open its `requests.jsonl`, `llm_responses.jsonl`
and `rows.jsonl` in VS Code.

### 3.3 Duplicate protection (run the same file again)
```
python -m src.integration data/incoming/batch_04_demo.json
```
Expected: `4 received, 0 written, 4 rejected`, all `INPUT_DUPLICATE`. No OpenAI calls were made.

---

## 4. Live demo: failure cases (pick one or more)

### 4.1 Bad input
```
python -m src.integration data/incoming/batch_03_invalid.json
```
Expected: `8 received, 0 written, 8 rejected`, each line with its own error code
(missing field, wrong type, empty text, future date, bad username, duplicates).

### 4.2 Google Sheets unreachable (`DEST_API_ERROR`)
```
$env:GOOGLE_SHEET_ID="wrong_id"
python -m src.integration data/incoming/batch_03_invalid.json
Remove-Item Env:GOOGLE_SHEET_ID
```
The wrong ID only lasts for this terminal. `Remove-Item` puts things back.

### 4.3 OpenAI unreachable (`LLM_API_ERROR`)
Needs a comment that is not in the sheet yet, so do this **before** the happy path (3.1):
```
$env:OPENAI_MODEL="no-such-model"
python -m src.integration data/incoming/batch_04_demo.json
Remove-Item Env:OPENAI_MODEL
```
Expected: 4 comments rejected with `LLM_API_ERROR`, nothing written.

### 4.4 Input file does not exist
```
python -m src.integration data/incoming/no_such_file.json
```
Expected: one line, `Run ... stopped: INPUT_INVALID_FILE ...`, and no crash.

---

## 5. Reproduce from a clean environment

This proves someone else can run the project from GitHub (briefing, Day 5).

```
cd $HOME\Desktop
git clone <your-repository-link> IG_test
cd IG_test
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item <path-to>\IG_comments_dashboard\.env .env
python -m pytest tests/ -q
python -m src.destination_client
```
Expected: `50 passed` and `Connection OK`. When you're done, delete the `IG_test` folder.

---

## 6. Useful extras

| What | Command |
|---|---|
| Save the test list as evidence | `python -m pytest tests/ -v --no-header \| Out-File -Encoding utf8 examples/test_results.txt` |
| Test the prompt on the sample comments (calls OpenAI, nothing written) | `python -m src.llm_transform` |
| See which OpenAI models your key can use | `python -c "from dotenv import load_dotenv; load_dotenv(); from openai import OpenAI; print(sorted(m.id for m in OpenAI().models.list() if 'mini' in m.id or 'nano' in m.id))"` |
| Leave the virtual environment | `deactivate` |
