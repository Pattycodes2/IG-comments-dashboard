# CLAUDE.md

Instructions for Claude Code in this project.

## Read first
- `briefing.md`: the Ironhack Project 1 brief.
- `contracts.md`: the source of truth for all rules.
- `agents.md`: scope, repository map, commands and out-of-scope list.

## How we work
- Work one step at a time. After each step, stop and wait for my approval before continuing.
- Before changing anything, explain in simple, non-technical language what you will do and why.
- Keep explanations short and clear. Write all files and comments in English.
- Follow `contracts.md` exactly. Ask me before changing it.
- Do not create files or folders outside the repository map in `agents.md` without asking.
- Do not write the whole project at once. Build only the current step.

## Model and token use
- Work with the lightest model that can do the task, and ask me before using a heavier one.
- Keep tool output short. When running tests, show only the last 5 lines unless a test fails.
- Ask for one file at a time, and only the parts that matter. Do not print whole files unless I ask.
- Remind me to run `/clear` in Claude Code between steps, so the next step starts with a clean history.

## Git
- Do not commit to Git yourself.
- After each step that passes its tests, remind me to commit, and suggest a short commit message in English.

## Progress log
- At the end of each step, write a log update that I can paste into the Ironhack project chat.
- Use this format:

```
Step: <name of the step>
Date: <date>
Done: <one line per item>
Tests: <result, e.g. 8 passed>
Next: <the next step>
```

- At the end of each work session, also remind me to paste the log update.

## Security
- Never open, print or copy the `.env` file.
- Never write API keys, tokens or passwords into any file.

## Current status (update me after each session)
- Done: project setup, input validation (`src/input_validation.py`), mock destination (`src/destination_client.py`), flow without the LLM (`src/integration.py`), 8 passing tests in `tests/`.
- Next: update `agents.md` (test command and repository map), commit the Day 2 files, then Day 3: the LLM step.

## Commands
- Tests: `python -m pytest tests/ -v`
- Run the flow: `python -m src.integration`