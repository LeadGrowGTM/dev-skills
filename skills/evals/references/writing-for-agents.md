# Writing documents an agent reads

These levers make an agent-consumed document (`SKILL.md`, `references/*.md`, `AGENTS.md`) shape the agent's *process* reliably. Adapted from Matt Pocock's `writing-for-agents` skill (`github.com/mattpocock/skills` at `4ae2317`, MIT).

## Context pointers

A **context pointer** (a skill description or an `AGENTS.md` doc link) names out-of-context material and states when to open it. Its *wording*, not its target, determines reliability. If a must-have target fails to load, sharpen the pointer first; inline the material only if sharpening fails.

Always-loaded pointers cost every turn, so prune them hardest:
- **Front-load the leading word** where triggering happens.
- **One trigger per branch** — collapse synonyms for the same branch.
- **Cut identity the body already carries.**

Treat a skill description edit as a hypothesis and grade it with the `evals/` confusion matrix.

## Context load vs cognitive load

- **Context load**: always-loaded tokens paid every turn (descriptions, `AGENTS.md`).
- **Cognitive load**: what the human tracks to know which doc exists. Spend it where human judgement matters.

Disclosed material behind a pointer trades always-on context load for one pointer line; unlinked material relies entirely on cognitive load.

## Information hierarchy & progressive disclosure

Documents mix **steps** (ordered actions) and **reference** (rules/facts consulted on demand). Place each item on the right tier:
1. **In-file step**: ordered actions every run takes.
2. **In-file reference**: rules consulted on demand (flat peer lists are fine).
3. **Disclosed reference**: separate file behind a pointer, loaded only when its branch triggers.

**Branching test:** inline what every branch needs; disclose what only some branches need. Inline branch-specific reference buries steps and causes coin-flip adherence.
- **Co-locate** a concept's definition, rules, and caveats under one heading.
- **Cure sprawl** (attention thinning across excess live lines) by disclosing branches or splitting sequences.

## Steps & completion criteria

End every step with a checkable, exhaustive **completion criterion**:
- **Clarity** prevents premature completion. Sharpen the criterion locally first; hide later steps behind a real context boundary (handoff/subagent) only if the bound is irreducibly fuzzy and rushing is observed.
- **Demand** drives legwork ("every modified model accounted for" beats "produce a change list"; "every rule applied" binds flat reference lists).

## Leading words & negation

A **leading word** (*lesson*, *fog of war*, *tracer bullets*, *red*) invokes a dense pretrained concept in one token. Repeat the token across prompts, docs, and code to anchor both invocation and execution; collapse verbose triads into one crisp word ("fast, deterministic, low-overhead" -> *tight*; "a loop you believe in" -> *red*).

**Avoid negation** where possible (*don't think of an elephant* activates the forbidden behaviour). State the target behaviour positively; use prohibitions only for hard guardrails and pair them with the positive target.

## Pruning

- **Single source of truth**: one authoritative place per rule; duplication inflates prominence and rots.
- **Trust the environment**: don't cache one-command lookups (`package.json`, `--help`, directory layout); document unwritten conventions, rationale, and hidden gotchas.
- **Cut sediment**: delete lines that no longer bear on the task rather than layering new caveats on top.
- **Delete no-ops**: instructions the model already follows by default waste context load. Test by running the doc, not debating; delete whole no-op sentences, and upgrade weak leading words (*be thorough* -> *relentless*).

## Applying to a plugin skill

- Description = pointer (front-loaded trigger branches only).
- `SKILL.md` = steps + router table; move branch-specific material to `references/`.
- Keep only rules that shift behaviour off the model's default; re-run trigger evals in README after any description edit.

## ATTRIBUTION

Adapted from `github.com/mattpocock/skills`
(`skills/productivity/writing-for-agents`, SKILL.md and SKILL-MECHANICS.md) at
`4ae2317`, MIT licensed.

MIT License

Copyright (c) 2026 Matt Pocock

Permission is hereby granted, free of charge, to any person obtaining a copy of
this software and associated documentation files (the "Software"), to deal in
the Software without restriction, including without limitation the rights to
use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of
the Software, and to permit persons to whom the Software is furnished to do so,
subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS
FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER
IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN
CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
