# Writing the spec, after the grilling stops

Pure synthesis of settled decisions into a durable spec file that a later session can act on without re-interviewing anyone. If gaps remain, return to Round 1 in `SKILL.md` instead of inventing answers.

Adapted from Matt Pocock's `to-spec` skill (`github.com/mattpocock/skills` at `4ae2317`, MIT, Copyright (c) 2026 Matt Pocock); tracker publishing and personal setup steps removed because here the spec lands in the task's brief or issue.

## 1. Ground in existing code

Read the touched code and its callers. Use the repo's existing vocabulary and respect recorded decisions.

## 2. Pin the test seams

Choose where the feature will be tested before writing the spec: prefer existing seams and the highest public boundary callers actually invoke (not private helpers). Fewer seams is better (one is ideal). Record and flag chosen seams in the spec so tests pin behaviour rather than implementation details.

## 3. Spec structure

Drop a heading only if genuinely empty; an empty "Out of scope" usually means no boundary was drawn.

```markdown
## Problem statement
The problem from the user's perspective.

## Solution
The solution from the user's perspective.

## User stories
Numbered list: "As an <actor>, I want <feature>, so that <benefit>", covering edge cases as well as the happy path.

## Implementation decisions
Modules built/modified, interfaces, schema/API contracts, and settled technical clarifications.
No file paths or code snippets (they rot fast). Exception: inline only the decision-rich core of a prototype (state machine, reducer, schema, type shape) and note it came from a prototype.

## Testing decisions
What makes a good test here (external behaviour, not internals), modules tested, and existing test prior art.

## Out of scope
What this deliberately excludes.

## Further notes
Any remaining context a later reader needs.
```

## 4. Hand off

Write the spec into the task's brief or issue and state it is ready to be sliced into thin end-to-end vertical slices. Do not start implementing in the same turn. Avoid re-interviewing, dumping chat transcripts, embedding file paths/snippets, or omitting test seams.
