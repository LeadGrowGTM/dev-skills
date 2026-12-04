# claude plugin eval

Built-in eval runner (Claude Code v2.1.269+). Runs each case in a fresh `claude -p` child with only the plugin loaded (no user settings, `CLAUDE.md`, other plugins, project `.claude/`, or MCP servers).

## Cases & graders

Use `scripts/new_case.py SLUG EXPECT "PROMPT"` to write `evals/<case>/prompt.md` and `graders/*.md`.
- `prompt.md` frontmatter: `name`, `tags`, `runs` (default 3), `max_turns` (default 10), `timeout_seconds` (default 300), `allowed_tools: [Read, Glob, Grep, Skill]`. Write/Edit/Bash/Web tools stay off unless passed via `--allow-tools`.
- **Skill fired / silent:** `type: tool_used`, `tool: Skill`, `input_match: '"skill"\s*:\s*"(?:[\w-]+:)?build"'` (add `min: 0` and `max: 0` for silent). One positive + silent graders for every other skill forms a confusion matrix. Never escape `-` (`\-` breaks JS `/u` regexes).
- **Reference read (depth):** `tool: Read`, `input_match: 'references/platforms\.md'` (add `max: 0` for must-not-read). Matches the Read attempt (proves routing, not reference quality).

## Running

```bash
claude plugin eval . --tag smoke --runs 2 --ablation none --trust-plugin \
  --no-publish --model claude-opus-5-5 --threshold 0 --max-cost-usd 10 --json r.json
```

- `--ablation none`: skip the useless no-plugin baseline arm on trigger tests.
- `--tag T` / `--case GLOB`: filter cases. `-j N`: concurrency (1-8).
- `--threshold X`: exit 1 below X (default 1.0); `0` collects without failing.
- `--max-cost-usd N`: hard ceiling; partial runs exit 2 with `"partial": true`.
- Exit codes: `0` pass, `1` below threshold or load error, `2` partial, `130`/`143` interrupted.
- Result JSON: `cases[].name`, `cases[].arms.with[].graders[].{name,passed,explanation}`, top-level `costUsd`.

## Cost & noise

- Measured ~$0.07/run (one Skill + one Read). Cost scales as `cases x runs` - state expected spend before running a paid pass, and always set `--max-cost-usd`.
- Run 2-3 times per case and judge only on the 40% held-out split.
- Obvious prompts often fire on the skill name alone; write near-misses and keyword-free paraphrases deliberately.
