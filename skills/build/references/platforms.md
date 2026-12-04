# Platform gotchas: Cloudflare Workers, trigger.dev, Supabase and Postgres

Verified real-project failures (2026-05 to 2026-10). Read the relevant platform section before writing or deploying. **Deploys, secret changes, and schedule changes require explicit user approval every time** — approval does not carry over to the next action.

## Cloudflare Workers (wrangler)

Deploy & recover:
- Check target first (`npx wrangler whoami`): `wrangler.jsonc` without `account_id` deploys to whichever account the login/`CLOUDFLARE_API_TOKEN` resolves to.
- Status & rollback: `npx wrangler deployments status`, `npx wrangler deployments list`, `npx wrangler rollback -y -m "<reason>"`, `npx wrangler tail --format json`.
- After rollback, `wrangler secret put` refuses until a deploy is active; use `wrangler versions secret put <NAME>`.
- Smoke checks alone miss broken deploys: run a real regression against the live URL and roll back on failure — retry once after ~30 s first (Durable Object switchover resets can fail good deploys).
- Brand-new `workers.dev` hostnames can return 404/1042 right after first deploy (retry 15 s apart); existing `workers.dev` can serve the previous build for 1-2 min and return 520 on the first upstream call — wait and retest before chasing a bug.
- REST API deploys without wrangler: explicitly enable `workers.dev` (`POST .../subdomain`, else 1042) and set filenames on FormData Blob parts (else 10021).
- Gitignore `.wrangler/` and stage files by name (never `git add -A`).

Secrets:
- Store secrets via `wrangler secret put`, never `[vars]` (plain text in config/dashboard).
- Pipe values from a file in a `umask 077` `mktemp -d` (`npx wrangler secret put NAME < "$f"`), never in argv.
- Secrets are per Worker and take effect on next deploy or `secret put` on that Worker; multiple Workers from one repo each need their own deploy.
- `secret put` only adds/updates; remove obsolete secrets with `wrangler secret delete`.
- Fail closed: return `503` if an auth secret is missing rather than serving ungated.

Runtime:
- Wrap every route handler so uncaught throws return JSON instead of Cloudflare's 1101 HTML page.
- Some bindings (e.g. `worker_loaders` sandbox) require Workers Paid (free plan fails deploy with `10195`).
- Never hit an OAuth upstream with rotating refresh tokens from `wrangler dev` — local refresh invalidates the deployed Worker's token.
- Bare curl to a streamable-HTTP MCP endpoint returning `400 Mcp-Session-Id header is required` is expected protocol — send `initialize` first.

## trigger.dev (v4)

Writing tasks:
- `maxDuration` counts compute time only, not hung `await`s: add wall-clock `Date.now()` deadlines to external-service loops.
- Fail loudly: zero-result scrapes and failed report sends must throw instead of reporting "completed".
- Make reruns idempotent in data: skip done rows and write with `upsert(..., { onConflict })`.
- Chain stages in code (`next.trigger(...)` after success) rather than timed separate crons.
- Write crons in UTC with local-time comment: `cron: "0 11 * * *", // 6am ET`.
- Import bare `@trigger.dev/sdk` (not deprecated `@trigger.dev/sdk/v3`).
- Document required `process.env` keys in the file header; project env vars apply to new runs without redeploy.

Deploying:
- Every deploy syncs code-declared schedules (adds and removes); count schedules and list tasks before/after to catch wrong-checkout deploys.
- Deploys ship the whole checkout: confirm HEAD contains live via `git merge-base --is-ancestor <live sha> HEAD`, and commit first (avoid `git.dirty`).
- Duplicate filenames across task directories break builds ("Two output files share the same path"; `*.test.ts` excluded).
- CLI requires a lockfile; pin SDK and CLI to the exact same version (avoid `npx trigger.dev@latest` drift).
- "Invalid project ref for this API key" = wrong project key; unset stray `TRIGGER_SECRET_KEY`/`TRIGGER_PROJECT_ID` so config picks the project.
- Roll back by redeploying the last good SHA (in-flight runs finish on their starting version).
- Secret-injecting wrappers can inject stale `GITHUB_TOKEN`/`GH_TOKEN`; run `git fetch`/`git push` outside them.

## Supabase and Postgres

Migrations:
- Merging to main applies nothing unless CI runs migrations: check the workflow and inspect live schema after.
- Make migrations idempotent (`IF NOT EXISTS`); guard prod-only table changes with `DO $$ BEGIN IF EXISTS (SELECT 1 FROM information_schema.tables ...) THEN ... END IF; END $$` for clean local runs.
- New schemas need `GRANT USAGE ON SCHEMA s TO service_role`, `GRANT ALL ON ALL TABLES IN SCHEMA s TO service_role`, and exposure in `PGRST_DB_SCHEMAS` (local vs prod lists often differ).
- Big tables: never direct `ADD CONSTRAINT ... UNIQUE`; run `CREATE UNIQUE INDEX CONCURRENTLY` then `ADD CONSTRAINT ... USING INDEX`, and audit every write path lacking `ON CONFLICT` first.
- Read column `CHECK` constraints before adding new status values.
- Functions owned by `supabase_admin` (`auth.*`, `storage.*`) require the dashboard SQL editor, confirmed by a read-only body check.

Timeouts & load:
- API roles have short statement timeouts (~8 s -> HTTP 500 `57014`); triggers on bulk upserts hit it — skip no-op updates and use small chunks (~50 rows).
- DB TCP proxies kill multi-minute queries regardless of client settings; run bulk DML in SQL editor or a server-side function.
- Never batch-hammer pg-meta `/pg/query` (takes down dashboard + apps).
- Planner stats (`n_live_tup`) go stale; run `ANALYZE` or `count(*)` before calling a table empty.

Schema drift & RLS:
- Inspect live tables, not repo DDL (missing columns fail with `42703`); schema-qualify names (`app.users`) when `search_path` is unset.
- RLS helpers: `security definer`, `set search_path = public`, `revoke all ... from public`, `grant execute ... to authenticated`. Policies target `to authenticated` and wrap `(select auth.uid())` (evaluated once per statement).
- Direct `pg` connections and service-role keys bypass RLS — enforce auth in server code.

Edge functions (self-hosted) & connections:
- Global `VERIFY_JWT: false` overrides per-function `verify_jwt = true` in `config.toml`; verify bearer secrets inside each function.
- Workers die at wall-clock limit (~60 s); move long jobs to a `pg_cron` queue calling the function via `pg_net` with a `supabase_vault` bearer.
- Add new env vars to both the functions compose service AND the host platform.
- Connection refused after infra changes -> check for stale host/port in stored connection strings first.
