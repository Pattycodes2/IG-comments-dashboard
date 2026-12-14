# agents.md

Instructions for any coding agent or developer working on this project.
Read this file completely before changing anything.

---

## 1. Project purpose

Build a small integration that takes Instagram comments from a fictional
restaurant, uses an LLM to classify and summarize them, and writes the
validated result to Google Sheets. A Looker Studio dashboard reads that sheet.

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
4. Validate the LLM response against section 2.
5. Resolve `primary_category` with the priority table in section 2 (code, not LLM).
6. Validate the output row against section 3.
7. Write the row to Google Sheets (tab `comments`).
8. Save evidence in `evidence/{run_id}/` (requests, responses, rows, errors) as in section 3.
9. Handle every failure in section 4.

**Day-by-day priority:** make the happy path work with OpenAI only before adding
anything else. Cohere fallback is Day 4.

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
├── README.md              # Purpose, setup, run instructions, file map
├── agents.md              # This file
├── contracts.md           # Input, LLM, output and failure contracts (source of truth)
├── .gitignore                 # Keeps .env, secrets and evidence/ out of git
├── src/
│   ├── input_validation.py    # Input contract checks (section 1)
│   ├── llm_transform.py       # OpenAI call, prompt, LLM response checks (section 2)
│   ├── output_validation.py   # Output row checks and category resolution (section 3)
│   └── integration.py         # Runs the full flow and writes to Google Sheets
├── data/
│   └── incoming/              # Synthetic Instagram JSON files (input)
├── evidence/                  # Output evidence, one folder per run (generated)
├── examples/                  # Valid and invalid examples from contracts.md
├── tests/                     # Automated tests
├── requirements.txt           # Python packages required to run the project
└── .env.example               # Names of environment variables, no values
```

Do not create new folders or top-level files without asking first.

---

## 5. Commands to run and test

> These commands are placeholders. Update them on Day 2 once the code exists.

```bash
# Install dependencies (from a clean virtual environment)
pip install -r requirements.txt

# Run the unit tests
pytest tests/

# Run the integration on the sample batch
python -m src.integration --input data/incoming/batch_01.json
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
- Variables used: `OPENAI_API_KEY`, `GOOGLE_SERVICE_ACCOUNT_FILE`,
  `GOOGLE_SHEET_ID`. Their names are listed in `.env.example`, with no values.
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
- Do not delete evidence folders from earlier runs.
- Explain each change in one or two sentences in the commit message or summary.

---

## 9. Out of scope

Do **not** build or add any of the following:
- AI agents, autonomous loops, or tools that let the LLM choose actions.
- MCP servers or MCP clients.
- RAG, embeddings, vector databases or document search.
- A real Instagram API connection or Meta app integration.
- Any destination other than Google Sheets (Slack is out of scope for now).
- A web interface or user login. The Looker Studio dashboard is built separately, in Looker Studio.
- Multi-tenant support or more than one restaurant.
- Any LLM provider other than OpenAI, until Day 4 (Cohere fallback).
- Any feature not listed in section 2.
