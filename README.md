# IG_comments_dashboard

> Status: **working**. The full flow runs end to end, with 50 automated tests and evidence from real runs in [`examples/`](examples/).

## Purpose

A restaurant receives comments on its Instagram posts. The social media team reads them by hand to find complaints, questions and customers who want to book a table.

This project builds an integration between two systems:
- **Source:** Instagram comments, simulated with synthetic JSON files that follow the shape of the Instagram Graph API comment object.
- **Destination:** Google Sheets, through its API. A "Dashboard" tab in the same sheet shows the results with formulas and charts.

An LLM (OpenAI) performs one defined transformation on each comment: it assigns categories from a closed list, detects the language and writes a short summary. It also copies the date and party-size words from booking comments, without interpreting them. Deterministic code handles validation, category priority, identifiers, duplicates and routing.

## Quick start

1. Install **Python 3.10+**, and get an **OpenAI API key**.
2. Create a virtual environment and install the packages:
   ```
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
3. Set up a **Google Sheet** with a service account (a "robot" Google account for the code).
4. Copy `.env.example` to `.env` and fill in your own settings. Never share this file.
5. Test, then run:
   ```
   python -m pytest tests/ -q
   python -m src.integration
   ```

Each step is explained in detail in [Setup and run](#setup-and-run).

## System flow

<pre>
 ┌──────────────────┐
 │ Instagram        │  (simulated JSON files)
 │ data/incoming/   │
 └────────┬─────────┘
          │  ① Input file read
          ▼
 ╔══════════════════╗
 ║ Input validation ║  ← deterministic code (contract section 1)
 ╚════════┬═════════╝
          │  valid comments only  (text field only)
          ▼
 ┌──────────────────┐
 │ OpenAI API (LLM) │  ← LLM: categories, language, summary, booking copy
 └────────┬─────────┘
          │  ② raw answer
          ▼
 ╔══════════════════╗
 ║ Output validation║  ← deterministic code (contract sections 2 and 3)
 ║ + category choice║     picks primary_category, checks booking text
 ╚════════┬═════════╝
          │  valid rows only
          ▼
 ┌──────────────────┐
 │ Google Sheets    │  ← destination (API)
 └────────┬─────────┘
          │  ③ read-only
          ▼
 ┌──────────────────┐
 │ Dashboard tab    │  ← formulas and charts in the same sheet (outside the code)
 └──────────────────┘

 Side outputs at every step:  evidence/{run_id}/  and  errors.jsonl
</pre>

## Trust boundaries

A **trust boundary** is a point where information moves from something we don't control into our system. At each point, we check what comes in.

1. **Instagram → our code.** Anyone can post a comment, including spam, broken data or text that tries to manipulate the AI. We check every comment before using it, and only the comment text is passed on.
2. **Our code ↔ the AI (OpenAI).** The AI can make mistakes or invent details. We treat its answer as a draft: we check its format, its categories, and that any dates or numbers it copied really appear in the original comment.
3. **Our code → Google Sheets.** A wrong entry here would show up as a wrong number on the dashboard. We block invalid rows, and we stop cell values from running as formulas.
4. **Passwords and keys.** API keys are kept in private settings, never in the code, the sheet or the logs.

## Contracts

All rules are in [`contracts.md`](contracts.md), which is the source of truth:

1. **Input contract:** required and optional fields, types, rejection rules.
2. **LLM contract:** task, context sent, output format, allowed categories, what the LLM must not invent.
3. **Output contract:** the 15 Google Sheets columns, category resolution, traceability.
4. **Failure handling:** every error code, retry rules, logging.

## Success criteria

We will consider the project successful when:

1. The full process works, from a sample batch of comments to the Google Sheet, with one command.
2. At least 95% of valid sample comments reach the sheet.
3. No invalid comment ever reaches the sheet.
4. Every rejected comment is listed in an error log with a clear reason.
5. We can show at least 4 different failure cases working as intended.
6. Running the same batch twice does not create duplicate rows.
7. Any row in the sheet can be traced back to the original comment and the run that created it.
8. Every date or number from a booking comment is copied from the original text, never invented.
9. Someone who has never seen the project can set it up and run it by following this README.
10. The automated tests pass.

## Results

Measured on 16 December 2026. Evidence is in [`examples/`](examples/README.md).

| # | Success criterion | Result | Evidence |
|---|---|---|---|
| 1 | Full process works with one command | ✅ Pass | `python -m src.integration` (runs `090236`, `171438`) |
| 2 | At least 95% of valid comments reach the sheet | ✅ Pass: **25/25 (100%)** | [Large batch run](examples/evidence/large_batch_25/rows.jsonl) |
| 3 | No invalid comment reaches the sheet | ✅ Pass | [Bad input run](examples/evidence/rejected_bad_input/errors.jsonl): 7 rejected, only the valid one written |
| 4 | Every rejected comment is logged with a clear reason | ✅ Pass | `errors.jsonl` in every failure run |
| 5 | At least 4 failure cases work as intended | ✅ Pass: **10** error codes shown | [examples/README.md](examples/README.md) |
| 6 | Running the same batch twice creates no duplicates | ✅ Pass | Second run: all comments skipped as `INPUT_DUPLICATE` |
| 7 | Any row can be traced to its comment and run | ✅ Pass | `comment_id`, `run_id`, `source_file` + 4 evidence files per run |
| 8 | Booking dates and numbers are copied, never invented | ✅ Pass | Hallucination check and test; [Spanish booking](examples/evidence/success_hard_cases/rows.jsonl) copied word for word |
| 9 | A newcomer can set up and run it from this README | ✅ Pass | Clean clone + new environment: 50 tests passed, connection OK |
| 10 | The automated tests pass | ✅ Pass: **50 passed** | [test_results.txt](examples/test_results.txt) |

**Found by the large batch:** the first run of 25 comments hit Google's per-minute
request limit, because the sheet was opened twice for every comment. 13 comments were
safely rejected with `DEST_API_ERROR` (no crash, nothing half-written). The code now opens
the sheet once per run. The rerun wrote 25 of 25.
[Failed run](examples/evidence/failure_google_quota/errors.jsonl).

## Screenshots

**Google Sheet (`comments` tab)**

![Google Sheet](examples/screenshots/google_sheet.png)

**Dashboard tab**

![Dashboard](examples/screenshots/dashboard.png)

The dashboard was first planned in Looker Studio. It was replaced by a "Dashboard" tab
in the same sheet, which updates the moment a row is written.


## Scope

**In scope:** one source (simulated Instagram JSON), one LLM provider (OpenAI), one destination (Google Sheets), one LLM transformation.

**Out of scope:** AI agents, MCP, RAG, a real Instagram or Meta connection, Slack, a web interface, multiple restaurants, a second LLM provider (fallback), and building the dashboard as code.

## Dependencies

| Package | Used for |
|---|---|
| `openai` | Calling the LLM |
| `gspread` | Writing rows to Google Sheets |
| `google-auth` | Service account login |
| `python-dotenv` | Reading secrets from `.env` |
| `pytest` | Running the tests |

Python 3.10 or newer. The package list is in `requirements.txt`.

## Environment variables

Names only, values are never stored in the repository:
- `OPENAI_API_KEY`
- `OPENAI_MODEL`
- `GOOGLE_SERVICE_ACCOUNT_FILE`
- `GOOGLE_SHEET_ID`

## Setup and run

Follow these steps to run the project on your own computer. The commands are for
Windows PowerShell. On Mac or Linux, see the note in step 2.

### 1. What you need
- **Python 3.10 or newer** ([download](https://www.python.org/downloads/)).
- An **OpenAI API key** ([get one](https://platform.openai.com/api-keys)).
- A **Google account**, to create the sheet where the results are written, and a **Google service account** with the Google Sheets API turned on, so the code can write to the sheet (see the setup steps below).

### 2. Get the code and create a virtual environment
A virtual environment is a private box for this project's packages, so they don't
mix with other projects on your computer.

```
git clone <this-repository-link>
cd IG_comments_dashboard
python -m venv .venv
.venv\Scripts\Activate.ps1
```
On Mac or Linux, activate it with `source .venv/bin/activate`.
You'll know it worked when you see `(.venv)` at the start of the line.

### 3. Install the packages
```
pip install -r requirements.txt
```

### 4. Set up Google Sheets
1. In [Google Cloud Console](https://console.cloud.google.com/), create a project,
   turn on the **Google Sheets API**, and create a **service account**
   (a "robot" Google account that the code uses).
2. Download the service account's **JSON key file**. Save it **outside** the
   project folder, so it can never be uploaded to GitHub by mistake.
3. Create a new Google Sheet with a tab called `comments`. In row 1, write these
   15 column names, one per cell, from A to O:
   `comment_id, media_id, username, timestamp, comment_text, primary_category,
   all_categories, language, summary, booking_date_time_text,
   booking_party_size_text, llm_provider, processed_at, run_id, source_file`
4. Click **Share** on the sheet, and add the service account's email address
   (it's inside the JSON key file, under `client_email`) as an **Editor**.

### 5. Add your settings
The code reads its settings from a file called `.env`, which stays on your computer
and is never uploaded. Make your own copy from the template:
```
Copy-Item .env.example .env
```
Open `.env` and fill in each line:

| Setting | What to write |
|---|---|
| `OPENAI_API_KEY` | Your OpenAI API key |
| `OPENAI_MODEL` | The OpenAI model to use, for example `gpt-5.4-mini-2026-03-17` |
| `GOOGLE_SERVICE_ACCOUNT_FILE` | The full path to your JSON key file from step 4 |
| `GOOGLE_SHEET_ID` | The long code in your sheet's web address, between `/d/` and `/edit` |

### 6. Check that everything works
Run the automated tests. They don't need OpenAI or Google, so they're free.
```
python -m pytest tests/ -q
```
Then check the connection to your Google Sheet:
```
python -m src.destination_client
```
You should see `Connection OK`.

### 7. Run the project
```
python -m src.integration
```
This reads the sample comments in `data/incoming/batch_01.json`, classifies them
with OpenAI, and writes one row per comment to your sheet. To process another
file, add its path at the end:
```
python -m src.integration data/incoming/batch_02.json
```
At the end, you'll see a short summary, such as `5 received, 5 written, 0 rejected`.
A record of each run is saved in `evidence/<run_id>/`.

## File map

| Path | What it is |
|---|---|
| `README.md` | This file: purpose, setup, how to run |
| `agents.md` | Instructions for coding agents: scope, rules, commands |
| `DEVLOG.md` | Development log: what was built each day, key decisions and results |
| `RUNBOOK.md` | Terminal commands to run the project, the live demo and a clean-environment test |
| `contracts.md` | Input, LLM, output and failure contracts (the source of truth) |
| `requirements.txt` | Python packages to install |
| `.env.example` | Names of the settings, with no values |
| `src/input_validation.py` | Checks each comment against the input contract |
| `src/llm_transform.py` | The prompt, the OpenAI call, the answer checks and the one retry |
| `src/output_validation.py` | Picks the primary category and checks each row before it is written |
| `src/destination_client.py` | Writes rows to Google Sheets, with retries and a connection check |
| `src/integration.py` | Runs the full flow and saves the evidence |
| `data/incoming/` | Sample input files: `batch_01.json` (sample), `batch_02.json` (hard cases), `batch_03_invalid.json` (bad input) |
| `tests/` | Automated tests (no real OpenAI or Google calls) |
| `examples/` | Input examples, one LLM result, one output row, evidence from real runs and test results. See [`examples/README.md`](examples/README.md) |
| `evidence/` | Created on each run, one folder per run (not uploaded to GitHub) |

## Demo

See [RUNBOOK.md](RUNBOOK.md), sections 3 and 4, for the live demo commands.
