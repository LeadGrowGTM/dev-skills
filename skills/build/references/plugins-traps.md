# Traps

Failures hit on real plugins. Read before writing anything. Append new entries at the bottom.

Format:
```
## <short symptom>
- Seen: <repo>, <YYYY-MM-DD>
- Symptom: <what the user or the test saw>
- Cause: <root cause>
- Fix: <what to write instead>
```

## Edits to an installed plugin vanish
- Seen: charlesdr-dev-loop, 2026-08-11
- Symptom: edits in the installed plugin disappear on update or never load.
- Cause: installs live in `~/.claude/plugins/cache/<marketplace>/<plugin>/<version>/`; updates replace the cache and `version` pins what loads.
- Fix: edit source repo, bump `version`, reinstall/update, restart. Keep persistent state in `${CLAUDE_PLUGIN_DATA}`.

## Two plugins share one name
- Seen: a forked plugin, 2026-09-30
- Symptom: adding the fork's marketplace silently repointed the existing upstream marketplace.
- Cause: forked `plugin.json` and `marketplace.json` kept the upstream `name`.
- Fix: check collisions across both manifests (step 2); rename both to repo name, bump major version, and verify both install cleanly together in one throwaway config.

## Shared token committed in `.mcp.json`
- Seen: an MCP plugin with a local backend, 2026-09-30
- Symptom: literal `SERVICE_TOKEN` tracked in `.mcp.json`.
- Cause: "one-click" install shipped a shared token instead of per-user config.
- Fix: `userConfig` with `sensitive: true` referenced via `${user_config.<key>}`, rewrite docs, rotate old token (owner's call). Verify 0 occurrences in cache and clean 401 on dummy token.

## Strict validate fails on the marketplace
- Seen: a remote-MCP plugin, 2026-09-30
- Symptom: `claude plugin validate --strict <repo-root>` fails: `No marketplace description provided`.
- Cause: missing top-level `description` in `marketplace.json` (only caught by validating marketplace root).
- Fix: add top-level `"description"` to `marketplace.json` and validate both marketplace and plugin roots.

## Evals cannot run in the throwaway config
- Seen: a remote-MCP plugin, 2026-09-30
- Symptom: `claude plugin eval` in fresh `CLAUDE_CONFIG_DIR` exits 2 (`Not logged in`).
- Cause: throwaway config has no credentials.
- Fix: run `claude plugin eval <plugin-root> --trust-plugin ...` with real login (sandboxes without installing; never copy credentials).

## Strict validate fails on the plugin root with `CLAUDE.md`
- Seen: a forked plugin, 2026-09-30
- Symptom: `claude plugin validate --strict <repo-root>` fails: `CLAUDE.md at the plugin root is not loaded as project context`.
- Cause: plugin rooted at repo root copies whole repo (including `CLAUDE.md`) into cache.
- Fix: move plugin into `plugin/` with `"source": "./plugin"` (symlink `.claude/commands` if needed), or `git mv CLAUDE.md .claude/CLAUDE.md` when root must stay.

## Empty value does not clear a sensitive option
- Seen: an MCP plugin with a local backend, 2026-09-30
- Symptom: `{"token":""}` via `--values-stdin` prints `No configuration changes` and keeps the old secret.
- Cause: `--values-stdin` ignores empty strings for already-set sensitive options.
- Fix: never rely on wiping a secret; overwrite with the new value or prompt the user to paste theirs.

## Plugin `bin/` CLI loses to an older copy on PATH
- Seen: a CLI plugin, 2026-09-30
- Symptom: `wiki` still ran old `~/.local/bin/wiki` after plugin install.
- Cause: Claude Code appends plugin `bin/` to the end of Bash PATH.
- Fix: list old PATH copies to remove alongside loose skills, and document `type -a <cli>` in `INSTALL.md`.

## PR carries someone's unpushed commits
- Seen: a remote-MCP plugin, 2026-09-30 (same as dockerize)
- Symptom: PR included unrelated local commits.
- Cause: worktree branched from local HEAD ahead of `origin/main`.
- Fix: `git fetch` and branch from `origin/<default>` (step 2).

## Plugin MCP server hidden by a manual server of the same name
- Seen: a remote-MCP plugin, 2026-09-30
- Symptom: `claude mcp list` showed only old user-scope server; plugin server hidden.
- Cause: user-scope MCP server shadows same-named plugin server.
- Fix: back up `~/.claude.json`, pipe old token into `claude plugin configure <id> --values-stdin`, then `claude mcp remove <name> -s user`; verify `plugin:<plugin>:<server> ... Connected`. Document in `INSTALL.md`.
