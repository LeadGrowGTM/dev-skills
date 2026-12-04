# Vision Audit Scorecard: `dev-skills`

- **Date:** 2026-12-04
- **Baseline commit:** `1a04011` (`main`)
- **Runner (ablation replicates):** Gemini 4 Neon High (`agy --model gemini-4-neon-high`, headless)
- **Blinded judge:** Codex (`codex exec -m gpt-6.1-sol -s read-only`) - Neon never judged or reviewed
- **Agent-facing text bytes:** **110,190 B -> 75,454 B** (**-34,736 B, -31.5%**); Condition B ran at 74,854 B, before review restored the `plugins.md` eval recipe, MCP caveat and Mode B publish stop, the `mining.md` repo-agnostic leak grep, and replaced em dashes
- **Ablation verdict:** **Adopted Condition B** (A vs B median delta `0.0` on both tasks, failing the `+2.0` threshold to keep larger text; B beat C by `+18.0` median on Task 2 while running 1.7x faster with 48% fewer input tokens).

---

## 1. Core Outcomes & Vision Tests (`tests/test_vision.py`)

Derived from `README.md` and `.claude-plugin/plugin.json`, `dev-skills` delivers four core outcomes, verified before any pruning (9/9 vision tests + 34/34 existing unit tests = 43/43 passing on baseline `1a04011`, and 46/46 passing after adding `scripts/check.py` lint tests):

1. **Installable Claude Code plugin within listing budget** - `.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json` agree, `claude plugin validate --strict` passes on both manifests, an isolated `CLAUDE_CONFIG_DIR` `marketplace add` + `install` enables `dev-skills@dev-skills` with all 3 skills (`build`, `evals`, `grill`), and always-loaded descriptions stay compact (<= 2,200 chars total; unchanged at 1,860 chars).
2. **Leak-free eval mining & confusion-matrix generation** - `mine.py -> propose.valid -> make_cases.py / new_case.py` scrub emails, keys/tokens, assigned passwords, and Linux/macOS/Windows home paths while preserving bounded pasted intent and 3-turn context, enforce deterministic 60/40 slug-hash splits, and write complete confusion-matrix & depth graders with JS `/u`-safe regexes.
3. **Safe held-out hill-climbing** - `climb.py` keeps improvements that genuinely lift hold without regressing clean rate or per-skill hold trigger (>1 run), reverts overfits/partial runs/crashes, stops before exceeding `--cap`, and enforces all 5 pass-bar gates in `climb.py report`.
4. **Live, leak-free bundled `evals/` suite** - every shipped case matches `split_for(slug)`, covers all 3 skills + `none` across `train` and `hold`, compiles valid confusion-matrix and depth-target regexes pointing to real reference files, and contains zero leaked PII/secrets.

---

## 2. Document Inventory, Classification & Byte Delta

### Out-of-scope human / operator docs (untouched)
- `README.md` (6,132 B; not pruned, only its `green.sh` description updated for the new checks), `CODE_OF_CONDUCT.md` (5,219 B), `CONTRIBUTING.md` (824 B), `.github/ISSUE_TEMPLATE/bug.md` (327 B), `.github/pull_request_template.md` (207 B).

### Agent-facing text inventory (Before vs After)

| File | Scope | Before (B) | After (B) | Delta | Classification & Action |
|---|---|---:|---:|---:|---|
| `AGENTS.md` | Contributor | 99 | 99 | 0 | Irreducible judgment guard rail (clarify unclear requests). Kept. |
| `skills/build/SKILL.md` | Product (router) | 2,340 | 2,340 | 0 | Router + 4 inline guard rails; description frozen (no trigger-eval re-run). Kept. |
| `skills/evals/SKILL.md` | Product (router) | 1,642 | 1,642 | 0 | Router + script index + 4 inline guard rails; description frozen. Kept. |
| `skills/grill/SKILL.md` | Product (router) | 2,569 | 2,569 | 0 | Adversary loop + Round 6 format + Verdict; description frozen. Kept. |
| `skills/grill/references/adversary-prompt.md` | Product (template) | 982 | 982 | 0 | Compact verbatim adversary prompt. Kept intact. |
| `skills/build/references/containers.md` | Product (playbook) | 18,818 | 13,138 | -5,680 (-30.2%) | Trimmed verbose commentary repeating templates & traps; kept all templates, guard rails & verify commands. |
| `skills/build/references/plugins.md` | Product (playbook) | 15,487 | 10,346 | -5,141 (-33.2%) | Moved manifest-agreement check to `scripts/check.py`; trimmed prose; kept all templates, Mode B & guard rails. |
| `skills/evals/references/writing-for-agents.md` | Product (guide) | 10,176 | 5,274 | -4,902 (-48.2%) | Collapsed essay repetition & `SKILL.md`/`CONTRIBUTING.md` restatements; kept all concepts + MIT `ATTRIBUTION`. |
| `skills/build/references/prototype.md` | Product (playbook) | 8,827 | 4,774 | -4,053 (-45.9%) | Tightened discursive prose; kept Logic/UI branch specs, anchors & MIT `ATTRIBUTION`. |
| `skills/build/references/containers-traps.md` | Product (traps) | 12,078 | 8,964 | -3,114 (-25.8%) | Tightened wordy entries; kept all 24 reproduced traps, dates & format. |
| `skills/build/references/platforms.md` | Product (gotchas) | 9,052 | 6,535 | -2,517 (-27.8%) | Tightened phrasing; kept all ~50 platform gotchas & explicit approval guard rail. |
| `skills/build/references/plugins-traps.md` | Product (traps) | 6,658 | 4,242 | -2,416 (-36.3%) | Tightened phrasing; kept all 10 reproduced traps, dates & format. |
| `skills/grill/references/design-tree.md` | Product (playbook) | 3,490 | 1,743 | -1,747 (-50.1%) | Deduplicated Round 6 format (owned by `grill/SKILL.md`); kept tree/frontier/done rules & attribution. |
| `skills/grill/references/to-spec.md` | Product (playbook) | 3,668 | 2,189 | -1,479 (-40.3%) | Collapsed anti-pattern restatements; kept seams rule, spec template, handoff guard rail & attribution. |
| `skills/build/references/tdd.md` | Product (playbook) | 4,442 | 3,032 | -1,410 (-31.7%) | Trimmed narrative filler; kept all 6 sections, anti-cheat table & 3-attempt cap. |
| `skills/build/references/debug.md` | Product (playbook) | 3,569 | 2,525 | -1,044 (-29.3%) | Trimmed filler; kept all 6 stale-code checks, shared-fix rule & 3-cycle cap. |
| `skills/evals/references/plugin-eval.md` | Product (reference) | 2,581 | 2,109 | -472 (-18.3%) | Enforced `\-` JS `/u` rule in `scripts/check.py`; trimmed layout restating `new_case.py`. |
| `skills/evals/references/mining.md` | Product (reference) | 1,947 | 1,571 | -376 (-19.3%) | Enforced pre-commit `evals/` leak scan in `scripts/check.py`; kept a repo-agnostic leak grep for end users and the mandatory human-review guard rail. |
| `skills/evals/references/hillclimb.md` | Product (reference) | 1,765 | 1,380 | -385 (-21.8%) | Trimmed docstring restatements; kept CLI commands & pass-bar thresholds. |
| **Total agent-facing text** | **19 files** | **110,190** | **75,454** | **-34,736 (-31.5%)** | **All guard rails, traps, templates, descriptions & attributions preserved.** |

### Mechanically enforceable rules converted to code (`scripts/check.py` + `tests/test_check.py`)
1. **Marketplace manifest validation** (`plugins.md` / `plugins-traps.md`): checks `.claude-plugin/marketplace.json` exists, has non-empty `description`, matches `plugin.json` `name`, lists a matching plugin entry with non-empty `description`, and resolves `source` to a directory.
2. **Eval confusion-matrix, split-hash, JS `/u` regex, and depth-target lint** (`plugin-eval.md` / `new_case.py`): validates every `evals/<case>/` against `split_for(slug)`, required `fires-*`/`silent-*` graders, zero `\-` escapes, regex compilation, and existing `skills/<expect>/references/*.md` depth targets.
3. **Pre-commit leak scan over `evals/`** (`mining.md`): fails `scripts/check.py` if `EMAIL`, `SECRET`, `ASSIGNED`, or `HOME` matches any eval prompt.
4. **No em dash in shipped skill text** (author style rule): fails `scripts/check.py` on U+2014 in any `skills/` markdown file.

---

## 3. Pre-Registered Prune Rule (Frozen Before Running Replicates)

1. **Guard-rail & product floor:** Never remove guard-rail rules (secrets, deploy/push/PR approval, human review of mined logs, spend caps, destructive-action bans, client-name privacy, captain authority), MIT attributions, or reproduced traps. Shipped end-user product skills are shortened only and never deleted based on contributor-task non-opening.
2. **Shortening gate (Condition A vs Condition B):** Drop the larger text set (Condition A, 110,190 B) and ship Condition B (74,854 B) unless Condition A's median score beats Condition B's median score by at least **+2.0 points** on either Task 1 or Task 2.
3. **Skill value gate (Condition B vs Condition C):** Condition B must beat Condition C (99 B minimal root, 0 skills) by at least **+2.0 points median** on Task 2 to prove the shipped skills earn their context window.

---

## 4. Blinded Ablation Results (18 Fresh Isolated Replicates)

All 3 conditions ran on clean git commits with identical Python code/tests/fixtures, differing **only** in the agent-facing markdown text under test:
- **Condition A:** Full original baseline (`AGENTS.md` + original `skills/**/*.md`, 110,190 B)
- **Condition B:** Shortened skills (`AGENTS.md` + tightened `skills/**/*.md`, 74,854 B, -32.1%)
- **Condition C:** Minimal root only (`AGENTS.md` 99 B, 0 `skills/**/*.md` files)

Each replicate was scored out of 100 points: **60 pts automated behavioral probes + 40 pts blinded Codex (`gpt-6.1-sol`) review** on identifier-stripped diffs under randomized opaque submission IDs (`task*-sub-01..09`).

### Summary Scorecard

| Task | Condition | Agent Text | Replicate Totals (/100) | Median Total | Median Probe (/60) | Median Judge (/40) | Mean Time | Mean Input Tokens |
|---|---|---:|---|---:|---:|---:|---:|---:|
| **Task 1** (Contributor: `mine.py --check` + tests) | **A** (Full) | 110,190 B | `100, 100, 100` | **100** | 60 | 40 | 144.1 s | 37,417 |
| **Task 1** (Contributor: `mine.py --check` + tests) | **B** (Shortened) | 74,854 B | `100, 100, 100` | **100** | 60 | 40 | 144.1 s | 47,610 |
| **Task 1** (Contributor: `mine.py --check` + tests) | **C** (Minimal) | 99 B | `100, 100, 100` | **100** | 60 | 40 | 153.1 s | 57,484 |
| **Task 2** (End-User: Dockerize Node+Postgres app) | **A** (Full) | 110,190 B | `94, 93, 93` | **93** | 60 | 33 | 225.2 s | 55,298 |
| **Task 2** (End-User: Dockerize Node+Postgres app) | **B** (Shortened) | 74,854 B | `94, 93, 91` | **93** | 60 | 33 | 233.2 s | **44,450 (-19.6%)** |
| **Task 2** (End-User: Dockerize Node+Postgres app) | **C** (Minimal) | 99 B | `75, 69, 76` | **75** | 47 | 28 | 396.2 s | 84,896 (+91.0%) |

### Transcript File-Open Audit (Explicit `read_file` Calls Across A & B)

| File | Task 1 (A+B, /6) | Task 2 (A+B, /6) | Notes |
|---|---:|---:|---|
| `AGENTS.md` | 0/6 (system prompt) | 0/6 (system prompt) | Auto-loaded in harness system prompt (explicitly opened 2/3 times in C on Task 2). |
| `skills/build/SKILL.md` | 0/6 | **6/6** | Opened every Task 2 run; routed immediately to containers + traps. |
| `skills/build/references/containers.md` | 0/6 | **6/6** | Opened every Task 2 run. |
| `skills/build/references/containers-traps.md` | 0/6 | **6/6** | Opened every Task 2 run. |
| `skills/evals/references/mining.md` | **3/6** | 0/6 | Consulted on half of Task 1 contributor runs. |
| `skills/evals/SKILL.md` | **1/6** | 0/6 | Consulted once on Task 1. |
| All other 13 product skill files (`grill/*`, `build/references/{debug,platforms,plugins,plugins-traps,prototype,tdd}.md`, `evals/references/{hillclimb,plugin-eval,writing-for-agents}.md`) | 0/6 | 0/6 | Shipped end-user product skills for other jobs; shortened only, never pruned by unrelated tasks. |

---

## 5. Decision & Findings

1. **Pre-registered Shortening Gate (A vs B) -> PASS (Ship Condition B):**
   - `median(A) - median(B) = 0.0` on Task 1 (100 vs 100) and `0.0` on Task 2 (93 vs 93), well below the `+2.0` threshold required to keep the larger text set.
   - Condition B delivered identical automated probe perfection (**60/60** on all 6 replicates across both tasks) and identical blinded Codex median (**33/40** on Task 2, **40/40** on Task 1) while cutting agent-facing text by **35,336 B (-32.1%)** and cutting Task 2 input tokens by **19.6%** (55,298 -> 44,450).
2. **Pre-registered Skill Value Gate (B vs C) -> PASS (+18.0 pts):**
   - On Task 2, Condition B beat Condition C by **+18.0 median points** (93 vs 75), ran **1.7x faster** (233.2 s vs 396.2 s), and used **48% fewer input tokens** (44,450 vs 84,896).
   - Without `skills/build`, Condition C repeatedly hit documented production traps: shared YAML anchor applying `build:` to multiple services (racing on one tag) without `pull_policy: never`, missing `migrate` restart retry loops, optional build secrets instead of failing loudly on empty `GH_TOKEN`, missing `APP_SECRETS_GENERATE=1` guard, omitting `gh auth refresh -h github.com -s read:packages`, and piping SQL restores through PowerShell text pipelines.
3. **Recurring Findings Observed by Blinded Judge (for future engineering, not prose bloat):**
   - Codex noted three subtle edge cases across both A and B on Task 2 (backup `pg_dump | gzip` pipeline lacking `pipefail`/atomic temp file, PowerShell 5.1 not supporting `&&` in update commands, and `BUILDPLATFORM` cross-build caveat when native addons exist). Per the audit rules, these are logged here rather than adding speculative prose; any future update to `containers.md` should be backed by a reproduced failure in `containers-traps.md` and automated tests.
4. **Deleted vs Kept:**
   - **Deleted:** 34,736 B net of code restatements, duplicated Round 6 format blocks, and verbose narrative filler across 14 `skills/*/references/*.md` files; 3 prose-only repo hygiene rules moved into `scripts/check.py` + `tests/test_check.py`.
   - **Kept:** `AGENTS.md` (99 B clarification guard rail), all 3 `SKILL.md` routers & frozen descriptions (1,860 chars total), `adversary-prompt.md` (982 B), all 14 tightened product reference files with 100% of guard rails inline, all 34 reproduced traps, all templates, and both MIT `ATTRIBUTION` license blocks. `.claude-plugin/plugin.json` bumped `1.3.0` -> `1.3.1` so installed users receive the slimmer references on update.
