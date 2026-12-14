# IG_comments_dashboard

> Status: **Day 1 (design)**. No code yet. Sections marked *TBD* will be completed as the project advances.

## Purpose

A restaurant receives comments on its Instagram posts. The social media team reads them by hand to find complaints, questions and customers who want to book a table.

This project builds an integration between two systems:
- **Source:** Instagram comments, simulated with synthetic JSON files that follow the shape of the Instagram Graph API comment object.
- **Destination:** Google Sheets, through its API. A Looker Studio dashboard reads the sheet.

An LLM (OpenAI) performs one defined transformation on each comment: it assigns categories from a closed list, detects the language and writes a short summary. It also copies the date and party-size words from booking comments, without interpreting them. Deterministic code handles validation, category priority, identifiers, duplicates and routing.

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
 │ Looker Studio    │  ← dashboard (outside the code)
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

## Scope

**In scope:** one source (simulated Instagram JSON), one LLM provider (OpenAI), one destination (Google Sheets), one LLM transformation.

**Out of scope:** AI agents, MCP, RAG, a real Instagram or Meta connection, Slack, a web interface, multiple restaurants, Cohere fallback before Day 4, and building the Looker Studio dashboard as code.

## Dependencies

| Package | Used for |
|---|---|
| `openai` | Calling the LLM |
| `gspread` | Writing rows to Google Sheets |
| `google-auth` | Service account login |
| `python-dotenv` | Reading secrets from `.env` |
| `pytest` | Running the tests |

Python 3.10 or newer. Exact versions will be pinned in `requirements.txt` after installation.

## Environment variables

Names only, values are never stored in the repository:
- `OPENAI_API_KEY`
- `GOOGLE_SERVICE_ACCOUNT_FILE`
- `GOOGLE_SHEET_ID`

## Setup and run

*TBD: will be written on Day 2, when the environment and code exist.*

## File map

*TBD: will be completed when the files exist. Planned structure is in [`agents.md`](agents.md), section 4.*

## Demo

*TBD: Day 5.*
