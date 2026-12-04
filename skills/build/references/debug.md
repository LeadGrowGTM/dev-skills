# Debugging, for agents

Goal: prove root cause with evidence, fix once where every caller benefits, and verify green with the exact check that failed. Read `references/tdd.md` too (the fix half uses its loop).

## 1. Build the loop before the theory

Before reading code to theorize, get **one fast, deterministic command** that goes red on the user's exact symptom (failing test, curl, CLI call with fixture, replayed payload); pin time/randomness/files, or loop flaky bugs until reproducible. If no repro is possible, stop and state what you tried and what access/log/payload you need — do not guess-and-patch.

## 2. Is it even running your code?

Check these before forming another hypothesis:
- **Installed copy vs source:** plugins, packages, and global CLIs run copies; reinstall (for Claude Code plugins: bump version + restart).
- **PATH order:** `type -a <cmd>` reveals shadowed symlinks earlier on PATH.
- **Stale deploy:** edge platforms may serve the prior build for 1-2 minutes; check serving version, wait, retest.
- **Config not reloaded:** `docker restart` skips `.env`; `docker compose up -d` recreates changed containers.
- **Wrong target:** print target (`wrangler whoami`, project id, branch-to-env mapping) before trusting results.
- **Env var "missing":** check how the target process injects secrets without printing their values.

## 3. Find the cause, not a symptom

- Change one thing at a time and re-run the loop after each change.
- State each hypothesis with the check that would falsify it, run it, and keep survivors with `file:line`.
- Separate diagnosis from fixing (diagnostic helpers return evidence, not patches).
- Trust live state (deployed schema, serving version, actual env) over docs/repo intent.
- "Completed" != "worked": inspect actual output, not exit status alone.
- Count real rows (`count(*)`) before calling a table empty; planner stats can say zero on a full table.

## 4. Fix it once

- Grep every caller of the function you change and fix in the shared function so siblings aren't left broken.
- Write the failing test first (`references/tdd.md` section 3), apply the fix, re-run the original step-1 loop until green, and remove temporary debug logging.
- Cap at **three full cycles** (hypothesis, check, fix); then stop and report what was ruled out and next candidates.

## 5. Report

- Symptom, loop command, and red output.
- Root cause (`file:line`) and ruled-out hypotheses.
- Fix, covering test, green output, and any sibling callers/systems with the same flaw.
