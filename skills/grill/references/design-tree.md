# The design tree and its frontier

Adapted from Matt Pocock's `grilling` skill (`github.com/mattpocock/skills` at `4ae2317`, MIT, Copyright (c) 2026 Matt Pocock). Adds dependency-ordered question selection to `SKILL.md`'s adversary loop.

## Tree & frontier

Model the plan as a **design tree** of dependencies, not a topic list: an arrow from parent to child means the child is only meaningful once the parent is settled (e.g. session store -> eviction policy -> in-flight request handling).

The **frontier** is every decision whose prerequisites are settled - answerable *now* without guessing.
- Ask the entire frontier in one numbered batch (using the `Q<n>` format in `SKILL.md`, worded so "yes" accepts the recommendation), then stop and wait.
- Hold downstream questions for a later round; asking them early creates quiet contradictions.
- Recompute the frontier after each round's answers rather than working a pre-written list.

## Facts are never frontier questions

Look up facts from files, commands, or docs yourself - never ask the human. If a lookup is still running, treat it as an unsettled prerequisite: hold only downstream questions and ask the rest of the frontier now.

## Composing with the adversary

- **Adversary** (rounds 1-5 in `SKILL.md`): generates attacks on the written plan; settle every fact-checkable attack from source or edit the plan.
- **Frontier** (round 6 gate): holds only attacks needing human intent, priority, or spend, releasing each once its prerequisites are settled.

## Done

The grill finishes only when the frontier is empty - every branch visited, nothing silently assumed, and shared understanding confirmed by the human. Do not act on the plan while any frontier question remains open.
