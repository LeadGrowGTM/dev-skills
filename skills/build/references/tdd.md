# Test-first, for agents

Goal: every required behaviour ships with code plus a check that fails without it, backed by real command output.

## 1. Read before you write

- Read requirements, `CLAUDE.md`/`AGENTS.md`/`CONTEXT.md` (if present), target code, and **every caller** of anything you will change (fix in the shared function, not one caller).
- Reuse existing test files, fixtures, and helpers - never create a duplicate test harness.

## 2. Baseline the feedback loop

Find the repo's verification command (task-named, or `package.json`/Makefile/`pyproject.toml`/CI) and run it **once before editing**; keep the output so pre-existing reds are distinct from new regressions. If no single command exists, create `scripts/green.sh` (`set -euo pipefail`, tests + lint + type-check) and note it.

## 3. Red, then green, one slice at a time

For each behaviour:
1. Write one failing test at the public seam (function, route, CLI, or component callers use - not private helpers).
2. Run it and confirm it fails **for the right reason** (assertion failure, not import/syntax error).
3. Write the minimum code to pass it and re-run.
4. Repeat for the next slice.

- **Bug fix:** reproduce the reported bug with a failing test first; if you cannot make it fail, you have not found it.
- **Expected values:** take from the spec or worked literals, never recomputed with the implementation's own formula.
- **Scope:** skip trivial one-liners; always test non-trivial logic (branches, loops, parsers, money, auth, deletes).

## 4. Green for real

Shortcuts that fake green never count:

| Shortcut | Rule |
|---|---|
| Edit assertion to match wrong output | Change expectations only when the spec says the old expectation was wrong; cite the spec line. |
| `skip`, `xfail`, `.only`, `@ts-ignore`, `# noqa`, `eslint-disable`, lowered thresholds | Keep checks as strict as found. |
| Special-case test input (`if input == "fixture"`) | Fix the general path. |
| Mock the thing under test | Mock only external boundaries you do not own (network, clock, paid APIs). |
| Catch and swallow errors | Failures must stay visible (throw or return an asserted error). |
| Delete a failing test | Only with explicit user approval, noted in the report. |

Stop after **three honest attempts** on the same red and report what you tried and learned.

## 5. Prove it, do not describe it

- Run the full verification command at the end (not just the new test) and keep the real pass/fail output.
- Proof for reviewers/CI is a re-runnable command or tool-written log, not a prose claim.
- If a check could not run (no DB/network/paid API), state what could not run and how to run it; never round "did not run" up to "passed".
- Prefer a script or hook over a prompt-only rule whenever a check can be enforced mechanically.

## 6. Report

- Each requirement -> covering test (`file:line`) -> implementing code.
- Baseline vs final output (real command output) and any pre-existing reds.
- Any tests changed/removed and why, plus anything unverified here.
