# Pluginize

Goal: a teammate runs `claude plugin marketplace add <owner>/<repo>` and `claude plugin install <name>@<marketplace>`, answers config prompts, restarts, and everything works - no copied folders, shared tokens, or hand-edited JSON.

Also follow Anthropic's `plugin-dev` skills if installed; official reference: https://code.claude.com/docs/en/plugins/manifest-reference.md. Repo-documented decisions win over this file.

**Read `references/plugins-traps.md` before writing anything.**

## 1. Pick the mode, or stop

- **Mode A (package):** skills, agents, commands, hooks, or MCP servers shared beyond one person (loose in `~/.claude/`, symlinked, or in a repo without a manifest; or fixing an existing plugin).
- **Mode B (plugin + service):** plugin's MCP server/CLI needs a self-hostable backend (Mode A + section 5 + `references/containers.md`).

Stop and say so when:
- Single-author personal skill -> keep in `~/.claude/skills/`.
- Skill mutates its own files to learn -> plugin cache overwrites on update; ship as git clone or record lessons via PR to source repo (as `dev-skills` does).
- Mostly secrets or personal config.

State verdict and mode in 1-2 lines before proceeding.

## 2. Inventory

List with `file:line` evidence:
- Components: skills (`SKILL.md`), agents (`agents/*.md`), commands (`commands/*.md`), hooks (`hooks.json`/`settings.json`), MCP servers (`.mcp.json`, `settings.json`, `~/.claude.json`), output styles, LSP servers. Resolve symlinks (`ls -la ~/.claude/skills`) and build in the owning source repo.
- Dependencies: `mcp__<server>__*` tools, CLIs on PATH, env vars, other plugins, backend URLs.
- **Secrets (never print values):** scan files and git history:
  `grep -rniE '(token|secret|key|password)["'"'"' ]*[:=]|Bearer [A-Za-z0-9._-]{16,}|sk-[A-Za-z0-9]{16,}|ghp_|github_pat_|nco_|xox[bp]-|eyJ[A-Za-z0-9]{20,}' <dir> | cut -c1-120`
  and `git log -p --all | grep -niE '<same pattern>' | cut -c1-80`.
  Report file + key name only -> each becomes a `userConfig` entry. If committed in history, tell the user it needs rotating - **never rotate it yourself**.
- **Name collisions:** `find "${PLUGINIZE_SEARCH_ROOT:-$HOME}" \( -path '*/.claude-plugin/plugin.json' -o -path '*/.claude-plugin/marketplace.json' \) -not -path '*/node_modules/*' -not -path '*/.claude/worktrees/*' -exec sh -c 'printf "%s %s\n" "$(jq -r .name "$1")" "$1"' _ {} \; | sort` plus `claude plugin list` and `claude plugin marketplace list` (compare `git -C <dir> rev-parse --git-common-dir` to ignore sibling worktrees). Duplicate plugin or marketplace names shadow/repoint each other.

Work in a git worktree off the owning repo's remote default branch (not local HEAD): `git fetch -q origin && D=$(git remote show origin | awk '/HEAD branch/{print $3}') && git worktree add ../<repo>-pluginize -b pluginize origin/$D` (no remote: HEAD). Never touch the user's working tree or delete/move files in `~/.claude/` yourself (list loose copies to remove at the end). Ask before skipping uncommitted/unpushed changes to packaged files. If no owning repo exists, `git init` in `~/<repos-parent>/<name>`.

## 3. Write the plugin

Root layout: `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `skills/<skill>/SKILL.md`, `agents/*.md`, `commands/*.md`, `hooks/hooks.json`, `.mcp.json`, `INSTALL.md`. If operator-only skills must not ship, place plugin in `plugin/` with root `marketplace.json` `"source": "./plugin"` (root plugins ship everything in `skills/`).

**plugin.json**
```json
{
  "name": "acme-example",
  "version": "1.0.0",
  "description": "One sentence: what it gives you.",
  "author": { "name": "Acme" },
  "userConfig": {
    "api_token": { "type": "string", "title": "API token", "description": "Where to get it, in one line.", "required": true, "sensitive": true },
    "api_url":   { "type": "string", "title": "API URL", "description": "Leave the default unless told otherwise.", "default": "https://api.example.com" }
  },
  "dependencies": []
}
```
- `name`: unique kebab-case (default: repo name); `version`: semver bumped on every release.
- Every secret = `userConfig` with `sensitive: true`; every URL = `userConfig` with `default`; every entry needs `type`, `title`, and `description` for strict validation. Declare plugin dependencies in `dependencies`, not README.

**.mcp.json**
```json
{ "mcpServers": { "example": {
  "command": "node",
  "args": ["${CLAUDE_PLUGIN_ROOT}/server/server.mjs"],
  "env": { "API_URL": "${user_config.api_url}", "API_TOKEN": "${user_config.api_token}" }
} } }
```
- Remote HTTP MCP: `{ "type": "http", "url": "${user_config.api_url}", "headers": { "Authorization": "Bearer ${user_config.api_token}" } }`.
- Paths use `${CLAUDE_PLUGIN_ROOT}` (ephemeral per update); persistent state goes in `${CLAUDE_PLUGIN_DATA}`.
- Ship prebuilt bundles or published packages (no `npm install` on user machines). Avoid `bin/` unless shipping a PATH CLI (claude.ai/Cowork reject plugins with `bin/`).
- Pass MCP config via `env` (`CLAUDE_PLUGIN_OPTION_<KEY>` works in hooks, not MCP; avoid `${user_config.*}` in shell-form hooks). Treat empty unset options as "not configured".
- **Hooks:** `SessionStart` must stay <1 s, non-blocking, exit 0; put setup in a user command.

**marketplace.json** (single-plugin repo):
```json
{ "name": "acme-example", "description": "One line: what this marketplace offers.", "owner": { "name": "Acme" },
  "plugins": [ { "name": "acme-example", "source": "./", "description": "Same sentence as plugin.json." } ] }
```

**INSTALL.md** (for non-JSON users): 1. What you get (1 sentence). 2. Install (`marketplace add`, `plugin install`; `gh auth login` if private). 3. Configure (`userConfig` prompts + `claude plugin configure <name>`). 4. Restart Claude Code + one verification prompt. 5. Update (`claude plugin update <name>@<marketplace>` + restart). 6. Top 3 troubleshooting fixes from this run & `references/plugins-traps.md`.

## 4. Verify (mandatory, in an isolated Claude config)

**Never install into the user's real config.** Prefix every command with `CLAUDE_CONFIG_DIR=$D` (shell exports don't persist across tool calls). Commit on `pluginize` before cloning:
```bash
D=$(mktemp -d); echo "$D"
CLAUDE_CONFIG_DIR=$D claude plugin marketplace list    # must be empty
claude plugin validate --strict <plugin-root>
claude plugin validate --strict <marketplace-root>     # if different
claude plugin validate --strict <plugin-root>/.claude-plugin/plugin.json
git clone -q --depth 1 file://<worktree> "$D/src"      # committed files only
CLAUDE_CONFIG_DIR=$D claude plugin marketplace add "$D/src/<marketplace-root-relative>"
CLAUDE_CONFIG_DIR=$D claude plugin install <name>@<marketplace>
printf '%s' '{"api_url":"...","api_token":"test"}' | CLAUDE_CONFIG_DIR=$D claude plugin configure <name>@<marketplace> --values-stdin
CLAUDE_CONFIG_DIR=$D claude plugin list
CLAUDE_CONFIG_DIR=$D claude plugin details <name>@<marketplace>
```
If any command ran without `CLAUDE_CONFIG_DIR=$D`, stop and tell the user. If `CLAUDE_CONFIG_DIR` isolation breaks in this Claude version, log it in `references/plugins-traps.md` and ask before proceeding.

Then verify behaviour:
- **Skill triggers** (one case per skill, max 6; name the rest): from the plugin root, `claude plugin eval init --bare <case>` scaffolds `evals/<case>/prompt.md` and `graders/criteria.md` (a paid LLM grader); replace it with `graders/fired.md` whose frontmatter is `type: tool_used`, `tool: Skill`, `input_match: '"skill"\s*:\s*"(?:[\w-]+:)?<skill>"'`. Add `evals/results/` to `.gitignore`. Run with the real login (throwaway config has no login) against the path, which installs nothing: `claude plugin list --json > /tmp/before.json; claude plugin eval <plugin-root> --trust-plugin --runs 1 --ablation none --model haiku --no-publish; claude plugin list --json | diff /tmp/before.json -`. MCP servers do not start during eval, so a skill that then calls its MCP may time out after firing; the trigger grader still counts.
- **MCP start & auth:** `CLAUDE_CONFIG_DIR=$D claude mcp list` + one read-only call (test token or clean auth error).
- **Secret grep:** grep `$D` for leaked secret values (on Linux, sensitive values live in `$D/.credentials.json` under `pluginSecrets.<id>.<key>`; on macOS use a dummy token and verify login Keychain). Clean up: `rm -rf "$D"`.

## 5. Mode B: the service behind the plugin

1. Package the service per `references/containers.md` first.
2. Ship `service/compose.yaml` using **published images only** (no `build:`; if images are not published yet, stop and say publishing comes first), fixed top-level `name:` (overridable via `COMPOSE_PROJECT_NAME` in tests), named volumes (no relative `./` bind mounts inside plugin cache), and no service echoing secrets to logs.
3. Add `backend` userConfig (`hosted` vs `local`).
4. Add `commands/setup.md` calling `node "${CLAUDE_PLUGIN_ROOT}/service/setup.mjs" $ARGUMENTS --data "${CLAUDE_PLUGIN_DATA}"` (Node for Windows portability; `${CLAUDE_PLUGIN_*}` passed as args since Bash env omits them). For `local`: `docker compose -f <dir>/compose.yaml up -d --wait`, read port & admin token via pipe (never argv/terminal), save via `claude plugin configure <name>@<marketplace> --values-stdin` (full id from `plugin list --json`), tell user to restart, idempotent on rerun; store port/choices in `${CLAUDE_PLUGIN_DATA}`.
5. Optional `SessionStart` hook for `local`: Node `fetch(url + '/health', { signal: AbortSignal.timeout(1000) })`; if down print `run /<name>:setup` and exit 0.
6. Verify both `hosted` and `local` (setup, health, MCP read, idempotent second setup) in isolated config.

## 6. When verification fails: fix, then teach the skill

Max 5 attempts per failure: read actual error, fix in worktree, re-run section 4 in a fresh isolated config. Generic reproduced-and-fixed causes go into `references/plugins-traps.md` (or fix this file) via PR to this plugin's source repo (never edit installed cache).

## 7. Report

- Verdict/mode; components found & destination; secrets found (file + key only, git history status).
- Worktree, branch, commit; verification output (validate, list, details token cost, evals, MCP, secret grep); traps/edits.
- User-only actions: rotate leaked secrets, remove old loose `~/.claude/` copies, push, merge, publish images, `claude plugin tag --push`.
