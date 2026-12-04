# Prototype

Throwaway code that answers **one design question**. Done when the question is answered; the answer survives, not the code. Adapted from Matt Pocock's `prototype` skill (`github.com/mattpocock/skills` at `4ae2317`, MIT).

## Pick the branch first

- **"Does this logic or state model feel right?"** -> [Logic](#logic-branch): one shareable HTML file driving the state machine through awkward cases.
- **"What should this look like?"** -> [UI](#ui-branch): radically different layouts on one route, toggled via `?variant=`.

If ambiguous, default to surrounding code (backend -> logic; page/component -> UI) and state that assumption at the top.

## Rules for both branches

1. **Throwaway & named as such:** place near its real home following repo conventions, clearly named as a prototype.
2. **Trivial to run:** one existing runner command or a double-clickable HTML file.
3. **No persistence unless persistence is the question:** keep state in memory (or an obviously throwaway scratch DB/file).
4. **No polish:** no tests, abstractions, future-proofing, or extra error handling beyond running cleanly.
5. **Surface full state:** render relevant state visibly after every action or variant switch.
6. **Capture answer, then artifact:** fold the validated decision into real code on main; commit the prototype itself to a throwaway branch off main and link it from the issue/spec.

## Logic branch

Use for business logic, state transitions, or data shapes that break under real edge cases.

1. **State the question visibly:** one intro paragraph at the top naming the state model and question.
2. **Isolate a portable pure module** in one `<script>` block (no DOM/document access; page calls in, nothing flows back) so it lifts straight into production. Pick the shape that fits:
   - Pure reducer `(state, action) => state` for discrete events on one state value
   - Explicit state machine when legal-action gating is part of the question
   - Small set of pure functions over plain data when stateless
   - Class/module with a clear method surface when internal state is inherent
3. **One self-contained HTML/CSS/JS file** (no framework, bundler, or server; written in domain language for non-developers), laid out top-to-bottom:
   1. Title + one-line question.
   2. Labelled current-state panel (not raw JSON), re-rendered after every click with recent changes highlighted.
   3. Always-available free-play buttons (one per action).
   4. Guided walkthrough tabs (happy path, tricky edge case, illegal action), each resetting to a known initial state with real step buttons.
   Use restrained styling (clean type, spacing, one accent colour).
4. **Capture:** lift the validated logic module into real code; push the HTML shell to the throwaway branch. Never wire to prod DBs or ship the HTML shell to production.

## UI branch

Use when deciding layout, hierarchy, or density.

- **A. Variants inside an existing page (default):** render on the real route (real header, sidebar, data, auth) gated by `?variant=` URL param. Strongly preferred over an isolated vacuum route.
- **B. New route (last resort):** only when no host page exists; name clearly as prototype and delete once decided.

Rules:
- Make variants **radically different** in information hierarchy and density, not minor cosmetic tweaks.
- Add a **floating bottom bar** showing the active variant and switching `?variant=` in one click.
- **No persistence** beyond the URL param.
- Fold the chosen design into the real page; archive the prototype on a throwaway branch.

## ATTRIBUTION

Adapted from `github.com/mattpocock/skills` (`skills/engineering/prototype`,
SKILL.md, LOGIC.md, UI.md) at `4ae2317`, MIT licensed.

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
