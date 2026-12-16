# agents.md

Instructions for any coding agent or developer working on this project.
Read this file completely before changing anything.

---

## 1. Project purpose

Build a small integration that takes Instagram comments from a fictional
restaurant, uses an LLM to classify and summarize them, and writes the
validated result to Google Sheets. A "Dashboard" tab in the same sheet reads it.

The main goal is the **contracts between the systems**. The LLM is one step
inside the integration. It does not control the workflow.

Full rules for input, LLM, output and failures are in `contracts.md`.
**`contracts.md` is the source of truth.** If this file and `contracts.md`
disagree, follow `contracts.md` and report the conflict.

---

## 2. Active scope

Build only this:
1. Load comments from JSON files in `data/incoming/`.
2. Validate each comment against the input contract (section 1 of `contracts.md`).
3. Send only the `text` field to the LLM (OpenAI) with the prompt and rules in section 2.
   Check duplicates against the sheet **before** the LLM call, so no money is spent on skipped comments.
4. Validate the LLM response against section 2.
5. Resolve `primary_category` with the priority table in section 2 (code, not LLM).
6. Validate the output row against section 3.
7. Write the row to Google Sheets (tab `comments`).
8. Save evidence in `evidence/{run_id}/` (requests, responses, rows, errors) as in section 3.
9. Handle every failure in section 4.

**Provider:** OpenAI only. A second provider (fallback) is out of scope.

---

## 3. System contracts (summary)

| Contract | Where | Key points |
|---|---|---|
| Input | `contracts.md` section 1 | Source: simulated Instagram JSON. Required fields: `id`, `text`, `username`, `timestamp`, `media_id`. |
| LLM | `contracts.md` section 2 | Sends only `text`. Returns `categories`, `language`, `summary`, two booking text fields. Never invents dates or numbers. |
| Output | `contracts.md` section 3 | Google Sheets, 15 columns (A to O). One row per valid comment. |
| Failures | `contracts.md` section 4 | Error codes, retry rules, logging. Invalid rows are rejected and logged; they are never written to Google Sheets. |

---

## 4. Repository map

```
IG_comments_dashboard/
├── README.md                  # Purpose, quick start, setup and run, file map
├── agents.md                  # This file: instructions for coding agents
├── contracts.md               # Input, LLM, output and failure contracts (source of truth)
├── DEVLOG.md                  # Development log: day-by-day progress and decisions
├── RUNBOOK.md                 # Terminal commands to run, demo and reproduce the project
├── requirements.txt           # Python packages required to run the project
├── .env.example               # Names of environment variables, no values
├── .gitignore                 # Keeps .env, .venv, caches and evidence/ out of Git
├── src/
│   ├── input_validation.py    # Input contract checks (section 1)
│   ├── llm_transform.py       # Prompt, OpenAI call, LLM answer checks, one retry (section 2)
│   ├── output_validation.py   # Category priority and output row checks (section 3)
│   ├── destination_client.py  # Google Sheets client, with retries and a connection check
│   └── integration.py         # Runs the full flow and saves the evidence
├── data/
│   └── incoming/              # Synthetic Instagram JSON files (input)
│       ├── batch_01.json          # Sample: 5 valid comments
│       ├── batch_02.json          # Hard cases: Spanish, spam, prompt injection, no party size
│       ├── batch_03_invalid.json  # Bad input: 7 of 8 comments break the contract
│       └── batch_04_demo.json     # New comments for the live demo
├── tests/                     # Automated tests (no real OpenAI or Google calls)
│   ├── test_input_validation.py
│   ├── test_llm_transform.py
│   ├── test_output_validation.py
│   ├── test_destination_client.py
│   └── test_integration.py
├── examples/                  # Evidence for review (explained in examples/README.md)
│   ├── README.md                  # What each example proves, with links
│   ├── input_valid.json           # Valid input example
│   ├── input_invalid.json         # Invalid input example
│   ├── llm_response.json          # One raw LLM answer
│   ├── output_record.json         # The row written for that answer
│   ├── test_results.txt           # Full list of tests and their result
│   └── evidence/                  # Copies of 5 real runs
│       ├── success_hard_cases/
│       ├── rejected_bad_input/
│       ├── failure_google_api/
│       ├── failure_openai_api/
│       └── failure_invalid_file/
└── evidence/                  # Created on every run, one folder per run_id (not in Git)

---

## 5. Commands to run and test

```bash
# Install dependencies (from a clean virtual environment)
pip install -r requirements.txt

# Run the unit tests
python -m pytest tests/ -v

# Check the Google Sheets connection (writes, reads back and removes one test row)
python -m src.destination_client

# Run the full flow (default file: data/incoming/batch_01.json)
python -m src.integration

# Run the full flow on another batch file
python -m src.integration data/incoming/batch_02.json
```

**Required test cases** (each one must have a test):
- Valid comment passes input validation.
- Each input error code from section 1 is triggered by a matching bad example.
- LLM response that is not valid JSON, is missing a field, or has a hallucinated booking text.
- Output row with mismatched `primary_category` is rejected.
- Duplicate `comment_id` is skipped.
- Google Sheets failure is retried, then logged as `DEST_API_ERROR`.

---

## 6. Definition of done

The work is done only when all of these are true:
- [ ] The happy path runs end to end with the sample batch.
- [ ] Every row in the sheet passes the output contract.
- [ ] At least 4 failure cases are handled and logged in `errors.jsonl`.
- [ ] Evidence files exist for the run (`requests.jsonl`, `llm_responses.jsonl`, `rows.jsonl`, `errors.jsonl`).
- [ ] `pytest tests/` passes.
- [ ] The project runs from a clean environment using only `README.md` instructions.
- [ ] No API keys, tokens or passwords appear in any file.

---

## 7. Rules for handling secrets

- API keys and credentials come only from environment variables.
- Variables used: `OPENAI_API_KEY`, `OPENAI_MODEL`, `GOOGLE_SERVICE_ACCOUNT_FILE`,
  `GOOGLE_SHEET_ID`. Their names are listed in `.env.example`, with no values.
- Keep the Google service account key file **outside** the project folder.
- Error messages show only the error type (for example `NotFoundError`), never a key,
  a file path to a key, or the sheet ID.
- Never print, log or save a secret. Not in evidence files, not in `errors.jsonl`.
- Never commit `.env` or the service account file. Add both to `.gitignore`.
- If a secret is found in code or in a file, stop and report it. Do not copy it anywhere.

---

## 8. Rules for changing files

- Do not change `contracts.md` without asking first. If a rule seems wrong,
  propose the change and wait for approval.
- Change only the files needed for the current task.
- Do not rename or move the files in the repository map.
- Keep the code in English: variable names, function names, comments and log messages.
- Every change to validation logic must have a matching test.
- Do not delete evidence folders from earlier runs. To submit evidence, copy the
  chosen run folders into `examples/evidence/` (the `evidence/` folder is not uploaded).
- Explain each change in one or two sentences in the commit message or summary.

---

## 9. Out of scope

Do **not** build or add any of the following:
- AI agents, autonomous loops, or tools that let the LLM choose actions.
- MCP servers or MCP clients.
- RAG, embeddings, vector databases or document search.
- A real Instagram API connection or Meta app integration.
- Any destination other than Google Sheets (Slack is out of scope for now).
- A web interface or user login. The dashboard is a "Dashboard" tab in Google Sheets, built by hand, not by the code.
- Multi-tenant support or more than one restaurant.
- Any LLM provider other than OpenAI (a Cohere fallback was planned, then left out:
  the briefing does not require it and the required path works with OpenAI).
- Any feature not listed in section 2.

---

## 10. Instructions clarified during implementation

Building the project showed where the first instructions were unclear. These
decisions are now part of the rules:

- **Duplicates are checked before the LLM call.** A comment already in the sheet is
  reported as `INPUT_DUPLICATE` and never sent to OpenAI. `OUTPUT_DUPLICATE` was
  removed from `contracts.md`, because the same check would never be reached twice.
- **Formula protection uses RAW mode.** Rows are written with
  `value_input_option="RAW"`. No apostrophe is added to cells.
- **Every raw LLM answer is saved**, including rejected ones, with its attempt number,
  so a failed comment still shows what the LLM said.
- **The model name lives in `.env` (`OPENAI_MODEL`)**, not in the code.
- **A broken input file stops its run cleanly** with one `INPUT_INVALID_FILE` line in
  `errors.jsonl` (`comment_id` is `null`). A broken comment never stops the others.
- **The checks stop at the first problem** in a comment or an answer, so each
  rejection has exactly one error code.
- **The sheet is opened once per run.** Opening it for every comment hit Google's
  per-minute quota on a 25-comment batch. The opening is retried like any other call.
- **Known limit:** a lost response from Google Sheets can cause a double write.
  See "Known limits" in `contracts.md`.
