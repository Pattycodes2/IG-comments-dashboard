Cohere is out. The code is finished, and I've prepared the docs pass. The three docs needed changes in many small places, so instead of a long list of edits, I made **full updated copies** of each file, starting from your current versions. Open each attached file, select all, copy, and paste it over the same file in VS Code.

**`contracts.md`**
- Cohere is removed. A new "Provider and settings" section covers OpenAI, `OPENAI_MODEL` in `.env`, temperature 0 and the 30-second limit.
- `OUTPUT_DUPLICATE` is removed. The sheet duplicate is checked before the LLM and logged as `INPUT_DUPLICATE`, which is what the code does.
- The example error messages now match what the terminal really prints.
- The invalid input example now says only **one** code is reported, because the checks stop at the first problem.
- The retry rules are exact: OpenAI's own automatic retries, and Google's 3 retries with 2, 4 and 6 seconds.
- The `run_id` examples use the real format, and the summary example is a real one from today.
- "What the user sees" now matches the code: the summary, then the rejected lines.

**`agents.md`** (this is the briefing's Day 4 item, "update `agents.md`")
- The repository map is up to date (real Google client, the 3 batch files, `examples/`).
- The commands are real (connection check, running other batch files).
- `OPENAI_MODEL` is added to the secrets list, plus "keep the key file outside the folder".
- Cohere is moved to out of scope, with the reason.
- **New section 10, "Instructions clarified during implementation":** what building the project taught us (duplicates before the LLM, RAW mode, saving every raw answer, clean stop on a broken file...). The briefing asks exactly for this.

**`README.md`**
- The status says the project is working (it no longer says "Day 1, no code yet").
- `OPENAI_MODEL` is added to the variables, and the "versions will be pinned" promise is removed.
- **File map** is filled in as a table. Only the Demo section stays *TBD* for Day 5.

**Two small fixes that need the terminal:**
1. **`.gitignore`:** the file on your computer still doesn't have `.pytest_cache/` (it probably wasn't saved). Add it and save. If you already pushed that folder, remove it from GitHub with:
   ```
   git rm -r --cached .pytest_cache
   ```
2. **Remove the invisible BOM** from the two example JSON files. This rewrites them with Python, which doesn't add one:
   ```
   python -c "import json; [open('examples/'+n, 'w', encoding='utf-8').write(json.dumps(json.loads(l), indent=2, ensure_ascii=False) + '\n') for n, f in [('llm_response.json', 'llm_responses.jsonl'), ('output_record.json', 'rows.jsonl')] for l in open('evidence/run_2026-12-16_111638/' + f, encoding='utf-8') if '17895695668004572' in l]"
   ```

Then run `python -m pytest tests/ -q` (expect 49 passed), re-create `examples/test_results.txt` with the same command as before, and **commit and push**: `Day 4: update docs, agents.md and examples`. After that, Day 4 is complete, and only Day 5 (the clean-environment run and the presentation) is left.