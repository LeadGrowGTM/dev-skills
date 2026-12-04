# Mining session logs into eval cases

`<evals>` is this skill's directory (parent of `references/`). Run from the plugin root (`--plugin` defaults to `.`). `mine.py` reads Claude Code logs only (`~/.claude/projects`); Codex logs are mostly machine-run lanes.

1. **Map** old/new skill names in JSON: `{"map": {"<skill>": "<expected skill or none>"}, "none": "<what belongs elsewhere>"}`. Map neighbouring skills to `none` for near-misses.
2. **Mine & scrub**: `python3 <evals>/scripts/mine.py --map <map.json> [--plugin DIR] [--logs ~/.claude/projects]` -> `<plugin>/evals/mine-out/candidates.jsonl` (keep gitignored; raw logs never leave the machine). `mine.py` scrubs emails, secrets/keys and home paths, and keeps pasted chat truncated to 400 chars, but **cannot catch client or person names** - step 4 is mandatory.
3. **Propose**: `python3 <evals>/scripts/propose.py --map <map.json>` labels mined candidates via `claude -p` and pads each skill to `--target` (default 40) with paraphrases and near-misses -> `evals/mine-out/proposed.jsonl`.
4. **Human review (mandatory)**: `jq -r '[.expect,.source,.prompt]|@tsv' evals/mine-out/proposed.jsonl`. Remove or fix real client/person names, wrong labels, or duplicates.
5. **Write cases**: `python3 <evals>/scripts/make_cases.py` (tags the first `--per-group` cases per `(expect, split)` as `smoke`). Before committing, grep `evals/` for emails, keys and home paths: `grep -rnE '[[:alnum:]._%+-]+@[[:alnum:].-]+\.[a-z]{2,}|sk-[A-Za-z0-9]{16,}|ghp_|github_pat_|/home/|/Users/|[A-Za-z]:.Users' evals/` must print nothing.
