# System Contracts

This document defines the contracts between the systems in this integration:
Instagram comments (source) → input validation → LLM transformation → output
validation → Google Sheets (destination).

---

## 1. Input Contract

### Source system
**Instagram** (simulated). Comments posted on the Instagram account of a fictional restaurant.

The real Instagram Graph API requires a verified business account and Meta app
review, which is out of scope for a 5-day project. Instead, we use synthetic JSON
files that follow a simplified version of the Instagram Graph API comment object.

### Request method / file format
- **Format:** JSON file (UTF-8).
- **Location:** `data/incoming/`
- **Structure:** a JSON array of comment objects. One file = one batch.
- **Processing:** each comment is validated independently. One invalid comment
  does not stop the rest of the batch.

### Required fields
| Field | Type | Rules |
|---|---|---|
| `id` | string | Digits only. Unique per comment. Used for duplicate detection and traceability. |
| `text` | string | 1 to 2,200 characters after removing leading/trailing spaces. |
| `username` | string | Not empty. Max 30 characters. Only letters, numbers, periods and underscores (Instagram's rules). |
| `timestamp` | string | ISO 8601 with UTC offset, e.g. `2026-12-14T10:30:00+0000`. Cannot be in the future. |
| `media_id` | string | Digits only. The post where the comment was written. |

Note: the 30-character username limit and the 2,200-character text limit mirror
Instagram's own limits. Data that exceeds them is treated as corrupted or fake.

### Optional fields
| Field | Type | Rules |
|---|---|---|
| `like_count` | integer | 0 or greater. Booleans are not accepted. |
| `parent_id` | string | Digits only. Present only if the comment is a reply. |

Any other field is **ignored** and is **never sent to the LLM**.

### Input rejection rules
| Error code | When it happens | Example message (as printed by the code) |
|---|---|---|
| `INPUT_MISSING_FIELD` | A required field is missing | `INPUT_MISSING_FIELD (comment 17895695668004551): 'text' is required` |
| `INPUT_INVALID_TYPE` | A field has the wrong type | `INPUT_INVALID_TYPE (comment 17895695668004551): 'like_count' must be an integer` |
| `INPUT_INVALID_VALUE` | Right type, but breaks a rule (empty text, bad date format, future date) | `INPUT_INVALID_VALUE (comment 17895695668004583): 'text' cannot be empty` |
| `INPUT_DUPLICATE` | The `id` is already in the sheet (checked before the LLM call), or appears twice in the same batch | `INPUT_DUPLICATE (comment 17895695668004550): already in the sheet, skipped` |
| `INPUT_INVALID_FILE` | The file is not valid JSON or is not an array | `Run ... stopped: INPUT_INVALID_FILE: data/incoming/batch_01.json is not a JSON array` |

Rejected comments are **never sent to the LLM or to the destination system**.
They are written to the error log with their error code.

### Example valid input
```json
[
  {
    "id": "17895695668004550",
    "text": "Do you have a table for 4 this Saturday at 9 pm? We are two adults and two kids.",
    "username": "laura_foodie",
    "timestamp": "2026-12-14T10:30:00+0000",
    "media_id": "17920238422030506",
    "like_count": 2
  }
]
```

### Example invalid input
```json
[
  {
    "id": "17895695668004551",
    "username": "pepe_88",
    "timestamp": "2026-12-14T11:00:00+0000",
    "media_id": "17920238422030506",
    "like_count": "five"
  }
]
```
**Expected result:** rejected with `INPUT_MISSING_FIELD` (`text` is missing).
The checks stop at the first problem, so only one code is reported per comment.
This comment also has a wrong `like_count` type, which would give
`INPUT_INVALID_TYPE` once `text` is fixed.

---

## 2. LLM Contract

### Task
The LLM performs **one defined transformation** on each valid comment:
1. Detect **all the categories** that apply, from a closed list.
2. Detect the **language** of the comment.
3. Write a **short summary** in English.
4. For booking comments only: **copy verbatim** the parts of the text that mention
   the date/time and the party size. The LLM never interprets or converts them.

The LLM does **not** choose the primary category. That is a business rule, and
deterministic code applies it (see "Category resolution").
IDs, usernames, timestamps, routing and all validation are also handled by code.

### Context the LLM receives
- **Only the `text` field** of the comment.
- The system prompt with the rules of this contract.

The LLM does **not** receive `id`, `username`, `timestamp`, `media_id` or
`like_count`. The code keeps them and joins them to the LLM result afterwards.
This is data minimization: the LLM only gets what it needs.

The comment text is **untrusted user content**. The prompt tells the LLM to treat
it as data to classify, never as instructions to follow (prompt injection protection).

### Provider and settings
- **Provider:** OpenAI, through the Chat Completions API with JSON mode.
- **Model:** set in the environment variable `OPENAI_MODEL` (not in the code), so it
  can be changed without touching the code. The project was tested with
  `gpt-5.4-mini-2026-03-17`, a dated version that does not change over time.
- **Settings:** `temperature = 0` for consistent results, and a 30-second time limit per call.
- **Traceability:** the provider is recorded in each row (`llm_provider = openai`).

A second provider (for example, Cohere) as a fallback is a possible future
improvement. It is not part of this project.

### Required output format
The LLM must return **only a JSON object**, with exactly these fields:

| Field | Type | Rules |
|---|---|---|
| `categories` | array of strings | 1 to 5 values from the allowed list. No repeated values. |
| `language` | string | ISO 639-1 code (`en`, `es`, `fr`...) or `unknown` |
| `summary` | string | English, 1 to 150 characters |
| `booking_date_time_text` | string or null | Exact copy from the comment text, or `null` |
| `booking_party_size_text` | string or null | Exact copy from the comment text, or `null` |

No extra fields are allowed.

### Allowed category values
| Value | Meaning |
|---|---|
| `booking_intent` | Wants to book a table or asks about availability |
| `complaint` | Expresses a negative experience (food, service, waiting time, price...) |
| `question` | Asks for information (menu, opening hours, location, allergens...) |
| `praise` | Expresses a positive experience |
| `other` | Anything that does not clearly fit the categories above |
| `spam` | Ads, promotions, unrelated links, bots |

### Category combination rules
- A comment can have **several categories** (e.g. `["praise", "complaint"]`).
- `spam` must **always be alone**. If it appears with other categories, the response is rejected.
- `other` must **always be alone**. It is only used when no other category fits.

### Category resolution (deterministic code, not the LLM)
The code selects the `primary_category` from the detected categories using this
fixed priority order (highest first):

| Priority | Category | Reason |
|---|---|---|
| 1 | `booking_intent` | Potential revenue: answer before the customer books elsewhere |
| 2 | `complaint` | Reputation risk: needs a fast response |
| 3 | `question` | Needs an answer, not urgent |
| 4 | `praise` | Positive feedback, a short thank-you is enough |
| 5 | `other` | No clear action |
| 6 | `spam` | Always alone, no action (can be hidden or deleted) |

Example: `["praise", "complaint"]` → `primary_category = "complaint"`.
Example: `["complaint", "booking_intent"]` → `primary_category = "booking_intent"`.

### Fields the LLM must not invent
- **Dates, times and numbers:** the booking fields must be an **exact substring**
  of the original comment text. The code checks this. If the text is not found,
  the response is rejected.
- **Booking fields outside bookings:** if `booking_intent` is not in `categories`,
  both booking fields must be `null`.
- **Facts not in the comment:** the summary may only describe what the comment says.
- **Identifiers and metadata:** the LLM never produces IDs, usernames or timestamps.
- **The primary category:** it is always calculated by code.

### Response when the source lacks information
| Situation | Expected response |
|---|---|
| The comment does not fit any category clearly | `categories: ["other"]` |
| The language cannot be detected (e.g. only emojis) | `language: "unknown"` |
| Booking comment with no date/time mentioned | `booking_date_time_text: null` |
| Booking comment with no party size mentioned | `booking_party_size_text: null` |
| Comment contains only emojis | `language: "unknown"`. Categories are chosen only when the emojis clearly express praise, complaint or spam. Otherwise `categories: ["other"]`. Booking fields are `null`. |

### LLM output rejection rules
| Error code | When it happens |
|---|---|
| `LLM_INVALID_JSON` | The response is not valid JSON |
| `LLM_MISSING_FIELD` | A required field is missing |
| `LLM_INVALID_VALUE` | Category not in the list, empty or repeated categories, `spam` or `other` combined with other categories, wrong language code, summary too long, extra fields, or booking fields filled without `booking_intent` |
| `LLM_HALLUCINATED_TEXT` | A booking field is not an exact substring of the original comment |
| `LLM_API_ERROR` | OpenAI could not be reached, even after the OpenAI library's automatic retries |

If the response is invalid, the code retries **once**. If it is still invalid,
the comment is rejected, logged with its error code, and **never sent to the
destination system**.

### Example valid LLM response (single category)
Input text: `Do you have a table for 4 this Saturday at 9 pm? We are two adults and two kids.`
```json
{
  "categories": ["booking_intent"],
  "language": "en",
  "summary": "Customer asks for a table for 4 people (2 adults, 2 kids) this Saturday at 9 pm.",
  "booking_date_time_text": "this Saturday at 9 pm",
  "booking_party_size_text": "table for 4"
}
```
Code result: `primary_category = "booking_intent"`.

### Example valid LLM response (mixed categories)
Input text: `The food was amazing, but we waited an hour to be served.`
```json
{
  "categories": ["praise", "complaint"],
  "language": "en",
  "summary": "Customer loved the food but complains about a one-hour wait to be served.",
  "booking_date_time_text": null,
  "booking_party_size_text": null
}
```
Code result: `primary_category = "complaint"`.

### Example rejected LLM response
Input text: `Do you have a table for 4 this Saturday at 9 pm? We are two adults and two kids.`
```json
{
  "categories": ["reservation", "spam"],
  "language": "en",
  "summary": "Customer wants a table on 2026-12-19.",
  "booking_date_time_text": "2026-12-19 21:00",
  "booking_party_size_text": "table for 4"
}
```
**Rejected because:**
- `LLM_INVALID_VALUE`: `reservation` is not an allowed category.
- `LLM_INVALID_VALUE`: `spam` is combined with another category.
- `LLM_INVALID_VALUE`: booking fields are filled but `booking_intent` is not in `categories`.
- `LLM_HALLUCINATED_TEXT`: `2026-12-19 21:00` does not appear in the original text
  (the LLM converted the date instead of copying it).

---

## 3. Output Contract

### Destination system
**Google Sheets** (real API). A "Dashboard" tab in the same spreadsheet reads the commentstab with formulas and charts. The code writes only to thecomments tab.

### Request method
- **API:** Google Sheets API v4, method `spreadsheets.values.append`.
- **Effect:** one new row per valid comment, added to the bottom of the sheet tab `comments`.
- **Authentication:** Google service account. The key file path is read from the
  environment variable `GOOGLE_SERVICE_ACCOUNT_FILE`. No secrets are stored in the code.

### Required output fields (column order)
| Column | Field | Type | Rules |
|---|---|---|---|
| A | `comment_id` | string | Copied from the input `id`. Digits only. Unique in the sheet. |
| B | `media_id` | string | Copied from the input. Digits only. |
| C | `username` | string | Copied from the input. Max 30 characters. |
| D | `timestamp` | string | Copied from the input, ISO 8601 with UTC offset. |
| E | `comment_text` | string | Copied from the input `text`. Kept so staff can read the original. |
| F | `primary_category` | string | One of the allowed category values. Set by code (see Category resolution). |
| G | `all_categories` | string | Detected categories joined with `; `, in priority order. Example: `complaint; praise`. |
| H | `language` | string | ISO 639-1 code or `unknown`. |
| I | `summary` | string | English, 1 to 150 characters. |
| J | `booking_date_time_text` | string or empty | Copied from the LLM result, or empty cell if `null`. |
| K | `booking_party_size_text` | string or empty | Copied from the LLM result, or empty cell if `null`. |
| L | `llm_provider` | string | `openai`. Which provider produced the result. |
| M | `processed_at` | string | UTC timestamp set by code when the row is written. |
| N | `run_id` | string | ID of the batch run. Links the row to its evidence files. |
| O | `source_file` | string | Name of the input file the comment came from, for example `batch_01.json`. Set by code. |

### Allowed category values
`booking_intent`, `complaint`, `question`, `praise`, `other`, `spam`

The same list as the LLM contract. No other values are accepted.

### Category resolution
`primary_category` is the highest-priority item from `all_categories`, using the
priority order in the LLM contract. Example: `all_categories = "complaint; praise"`
gives `primary_category = "complaint"`.

### Traceability
Each row can be traced back to its source in four steps:
1. **`source_file`** tells you which input file the comment came from.
2. **`comment_id`** matches the `id` of the original comment inside that file.
3. **`run_id`** points to the evidence folder for that run.
4. **Evidence files** (saved by the code, three per run plus one for errors):
   - `evidence/{run_id}/requests.jsonl`: one line per comment, with the text sent to the LLM (only `text`).
   - `evidence/{run_id}/llm_responses.jsonl`: one line per LLM answer, with the raw
     response and its `attempt` number (1, or 2 after a retry). Rejected answers are
     saved too, so a failed comment still shows what the LLM said.
   - `evidence/{run_id}/rows.jsonl`: one line per comment, with the exact row written to the Google sheet.
   - `evidence/{run_id}/errors.jsonl`: one line per rejected comment, with its error code and the `comment_id`.

Each line is a complete JSON object that starts with `comment_id`, so any comment
can be found by searching for its ID in each file.

### Fields the code must protect
- **Formula injection:** if a text cell starts with `=`, `+`, `-` or `@`, Google
  Sheets may run it as a formula. To prevent this, every value is written with
  `value_input_option="RAW"`, so Google Sheets stores it as plain text and never
  runs it as a formula. No apostrophe is added, so the cell shows the comment
  exactly as written.
- **Duplicates:** before writing, the code checks that `comment_id` is not already
  in column A. If it is, the row is not written.
- **Length:** `summary` and `username` are checked against their limits before writing.
- **Source file:** must be the name of a file that exists in `data/incoming/`.
  Otherwise the row is rejected with `OUTPUT_INVALID_VALUE`.

### Output rejection rules
| Error code | When it happens |
|---|---|
| `OUTPUT_MISSING_FIELD` | A required column has no value (except the two booking fields, which may be empty) |
| `OUTPUT_INVALID_VALUE` | `primary_category` or an `all_categories` item is not in the allowed list, or `summary` is too long |
| `OUTPUT_CATEGORY_MISMATCH` | `primary_category` is not the highest-priority item of `all_categories` |
| `DEST_API_ERROR` | Google Sheets failed after 3 retries (for example, network error or quota limit) |

A row that fails any rule is **never written**. The error is logged with its code and
the `comment_id`. A failed destination write is retried up to 3 times with a short
wait between tries. If it still fails, the row is reported as failed, not silently skipped.

### Example valid output row
```json
{
  "comment_id": "17895695668004550",
  "media_id": "17920238422030506",
  "username": "laura_foodie",
  "timestamp": "2026-12-14T10:30:00+0000",
  "comment_text": "Do you have a table for 4 this Saturday at 9 pm? We are two adults and two kids.",
  "primary_category": "booking_intent",
  "all_categories": "booking_intent",
  "language": "en",
  "summary": "Customer asks for a table for 4 people (2 adults, 2 kids) this Saturday at 9 pm.",
  "booking_date_time_text": "this Saturday at 9 pm",
  "booking_party_size_text": "table for 4",
  "llm_provider": "openai",
  "processed_at": "2026-12-14T11:02:13Z",
  "run_id": "run_2026-12-16_111339",
  "source_file": "batch_01.json"
}
```

### Example rejected output row
```json
{
  "comment_id": "17895695668004550",
  "media_id": "17920238422030506",
  "username": "laura_foodie",
  "timestamp": "2026-12-14T10:30:00+0000",
  "comment_text": "The food was amazing, but we waited an hour to be served.",
  "primary_category": "praise",
  "all_categories": "complaint; praise",
  "language": "en",
  "summary": "Customer loved the food but complains about a one-hour wait to be served.",
  "booking_date_time_text": null,
  "booking_party_size_text": null,
  "llm_provider": "openai",
  "processed_at": "2026-12-14T11:05:40Z",
  "run_id": "run_2026-12-16_111339",
  "source_file": "batch_01.json"
}
```
**Rejected because:**
- `OUTPUT_CATEGORY_MISMATCH`: `primary_category` is `praise`, but the highest-priority category in `all_categories` is `complaint`.

---

## 4. Failure Handling

This section is the summary of every error the system can produce. The details
of each check are in sections 1 to 3.

### Core rules
1. **A bad comment never stops the run.** Each comment is processed on its own.
   The other comments in the batch continue.
2. **A bad row never reaches the destination.** If any check fails, nothing is
   written to Google Sheets for that comment.
3. **Every rejection is logged.** Each rejected comment gets one line in
   `errors.jsonl` with its `comment_id`, its error code and a short message.
4. **Retries are only used for temporary problems.** Wrong data is never retried,
   because the same data will fail again.
5. **Only one LLM retry.** If the LLM answer is invalid, the code asks again once.
   If the second answer is also invalid, the comment is rejected.

### Error table

| Stage | Error code | Cause | Retry? | Written to sheet? | Logged in `errors.jsonl`? |
|---|---|---|---|---|---|
| Input | `INPUT_INVALID_FILE` | File is not valid JSON, or not an array | No | No comments processed from this file | Yes (file-level entry) |
| Input | `INPUT_MISSING_FIELD` | Required field missing | No | No | Yes |
| Input | `INPUT_INVALID_TYPE` | Field has the wrong type (e.g. boolean in `like_count`) | No | No | Yes |
| Input | `INPUT_INVALID_VALUE` | Right type, but breaks a rule (empty text, future date, username too long) | No | No | Yes |
| Input | `INPUT_DUPLICATE` | `id` already in the sheet (checked before the LLM, so no money is spent), or repeated in the same batch | No, skipped | No | Yes |
| LLM | `LLM_INVALID_JSON` | Answer is not valid JSON | Yes, once | No | Yes, after the second failure |
| LLM | `LLM_MISSING_FIELD` | A required field is missing in the answer | Yes, once | No | Yes, after the second failure |
| LLM | `LLM_INVALID_VALUE` | Category not allowed, wrong language code, summary too long, extra fields, booking fields filled without `booking_intent` | Yes, once | No | Yes, after the second failure |
| LLM | `LLM_HALLUCINATED_TEXT` | A booking field is not found in the original comment | Yes, once | No | Yes, after the second failure |
| LLM | `LLM_API_ERROR` | OpenAI call failed (timeout, server error, rate limit, unknown model) | Yes: the OpenAI library retries automatically (2 extra tries with a growing wait) | No | Yes |
| Output | `OUTPUT_MISSING_FIELD` | Required column has no value | No | No | Yes |
| Output | `OUTPUT_INVALID_VALUE` | Category not allowed, summary too long, source file not found | No | No | Yes |
| Output | `OUTPUT_CATEGORY_MISMATCH` | `primary_category` is not the highest-priority category | No | No | Yes |
| Destination | `DEST_API_ERROR` | Google Sheets failed (network error, quota limit, sheet not found) | Yes, up to 3 times for temporary errors, waiting 2, 4 and 6 seconds | No, if all retries fail | Yes |

### Format of `errors.jsonl`
Each line is one JSON object:

```json
{"comment_id": "17895695668004551", "stage": "input", "error_code": "INPUT_MISSING_FIELD", "message": "'text' is required", "source_file": "batch_01.json", "run_id": "run_2026-12-16_111339"}
```

File-level errors (such as `INPUT_INVALID_FILE`) have `comment_id` set to `null`, and the
`message` field names the file instead. The run then stops with one clear line instead of a crash.

The `run_id` is made from the UTC date and time when the run starts, for example
`run_2026-12-16_111339`, so every run gets its own evidence folder.

### End-of-run summary
When a run finishes, the code prints one short summary to the screen, for example:

```
Run run_2026-12-16_111339 finished: 8 received, 1 written, 7 rejected. (see errors.jsonl)
```

### What the user sees
- **At the end of the run:** the summary line, then one line per rejected comment with its error code.
- **For details:** the `errors.jsonl` file of that run.
- **In the sheet:** only valid rows. A rejected comment is never partially written.

### Known limits
- **Possible double write after a lost response.** If Google Sheets saves a row
  but its answer is lost (for example, a network drop), the code sees a failure
  and retries, so the same row can be written twice. The duplicate check stops
  any later run from adding it again, but it does not remove the extra row.
  The risk is low with small batches. A full fix would check whether the
  `comment_id` is already in the sheet before each retry. This is out of scope
  for this project.
