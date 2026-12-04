# Dockerize

Goal: a user with only Docker Desktop runs `docker compose up -d` (no bash, no git, no hand-written secrets) and gets a working stack on Windows, Mac (Apple Silicon), and Linux.

Also follow Docker's official skills if installed (`docker-project-foundations`, `docker-build-strategies`, `docker-compose-patterns`, `docker-destructive-guardrails`); this file wins on conflict.

**Read `references/containers-traps.md` before writing anything.**

## 1. Qualify first

Dockerize only if at least two apply:
- Runs continuously (API, worker, dashboard, DB-backed app).
- Needs >1 runtime or system dependency (Postgres, Redis, Ollama, native libs; hosted APIs/Supabase reached only via key do NOT count).
- Users need isolated copies with their own data.
- Must run identically on Windows, Mac, and Linux.

Stop and recommend a lighter path for: Claude Code plugins/skills, single CLIs (`npm i -g`, `pip install`), shared hosted services (hand out URL + key), or apps needing a logged-in browser, GUI, or host hardware. State verdict + reason in 1-2 lines before writing anything.

## 2. Read the repo

Gather with `file:line` evidence:
- Runtime & version (`package.json` engines, `.nvmrc`, `.python-version`, `pyproject.toml`, lockfile).
- Build, start, migration, and seed commands; ports and health route (add minimal `/health` if absent).
- Every env var (`process.env`, `import.meta.env`, `os.environ`, `getenv`, `Settings(`): classify as **secret** (generate), **dependency URL** (compose service), **external key** (user supplies), or **setting** (default).
- External services (which run in compose vs stay external) and private deps (`github:`/git URLs, private registries).

Work in a git worktree off the remote default branch (not local HEAD, which may carry unpushed commits): `git fetch -q origin && D=$(git remote show origin | awk '/HEAD branch/{print $3}') && git worktree add ../<repo>-dockerize -b dockerize origin/$D` (no remote: HEAD; reuse existing `dockerize` branch if present). Never touch the user's working tree; report excluded local/uncommitted changes. Reuse existing Docker files and respect documented repo decisions (e.g. a managed DB stays an external key with no `db`/`migrate`/`backup` service).

## 3. Write the files

### Dockerfile
- Line 1: `# syntax=docker/dockerfile:1`. Multi-stage: `build` stage with full tooling; pinned slim final stage with runtime output + prod deps only.
- Arch-independent output (bundled JS, Go with `GOARCH`): `FROM --platform=$BUILDPLATFORM ... AS build` and no `RUN` in the final stage (builds arm64 without QEMU).
- Copy lockfile + install deps before source. Non-root `USER`, exec-form `CMD`/`ENTRYPOINT`, `EXPOSE` port.
- Create `/run/app-secrets` owned by runtime user (`RUN mkdir /empty` in build, `COPY --from=build --chown=<user>:<user> /empty /run/app-secrets`) so Docker seeds named-volume ownership for non-root writes.
- Install `ca-certificates` on slim/distroless bases for outbound TLS.
- Private deps: `RUN --mount=type=secret,id=gh_token ...` and fail loudly if empty (`test -s /run/secrets/gh_token || exit 1`); pass in compose via `build: { context: ., secrets: [gh_token] }` + top-level `secrets: { gh_token: { environment: GH_TOKEN } }`, built with `GH_TOKEN=$(gh auth token) docker compose up --build`.
- Copy `docker-entrypoint.sh` as `ENTRYPOINT`.
- `.dockerignore`: `.git`, `node_modules`, `.venv`, `.env*` (keep `!.env.example`), build output, test data.

### docker-entrypoint.sh (secrets without host bash)
```sh
#!/bin/sh
set -e
# Only compose sets APP_SECRETS_GENERATE. Hosted deploys (Railway, Cloud Run) skip this.
if [ "${APP_SECRETS_GENERATE:-}" = 1 ]; then
  for n in POSTGRES_PASSWORD APP_ADMIN_TOKEN; do
    f=/run/app-secrets/$n
    [ -s "$f" ] || { head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n' > "$f"; chmod 444 "$f"; }
  done
fi
if [ -d /run/app-secrets ]; then
  for f in /run/app-secrets/*; do
    [ -f "$f" ] || continue
    name=$(basename "$f")
    eval "[ -n \"\${$name:-}\" ]" || export "$name=$(cat "$f")"
  done
fi
exec "$@"
```
Explicit user env vars win over generated files. Runs as the non-root image user (no root helper container).

### compose.yaml
Starts with no `.env` and no source checkout (default `image:` pulls published ghcr tag; devs add `--build`).
```yaml
services:
  secrets-init:            # one-shot, non-root: generates missing secrets once
    image: ${APP_IMAGE:-ghcr.io/<owner>/<repo>:latest}
    pull_policy: never
    environment: { APP_SECRETS_GENERATE: "1" }
    command: ["true"]
    volumes: [app-secrets:/run/app-secrets]

  db:
    image: pgvector/pgvector:pg16           # pinned; postgres:16-alpine if no vectors
    user: postgres
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: app
      POSTGRES_PASSWORD_FILE: /run/app-secrets/POSTGRES_PASSWORD
    volumes: [db-data:/var/lib/postgresql/data, app-secrets:/run/app-secrets:ro]
    depends_on: { secrets-init: { condition: service_completed_successfully } }
    healthcheck: { test: ["CMD-SHELL", "pg_isready -U app -d app"], interval: 5s, timeout: 3s, retries: 10, start_period: 10s }
    restart: unless-stopped

  migrate:                 # one-shot: idempotent migrations; retries because `restart` skips depends_on
    image: ${APP_IMAGE:-ghcr.io/<owner>/<repo>:latest}
    pull_policy: never
    command: ["sh", "-c", "for i in $$(seq 60); do npm run migrate && exit 0; sleep 2; done; exit 1"]
    environment: { DATABASE_HOST: db }
    volumes: [app-secrets:/run/app-secrets:ro]
    depends_on: { db: { condition: service_healthy } }

  app:
    image: ${APP_IMAGE:-ghcr.io/<owner>/<repo>:latest}
    build: .
    ports: ["127.0.0.1:${APP_PORT:-3000}:3000"]
    environment: { DATABASE_HOST: db }
    volumes: [app-secrets:/run/app-secrets:ro]
    depends_on: { migrate: { condition: service_completed_successfully } }
    healthcheck: { test: ["CMD", "node", "-e", "fetch('http://localhost:3000/health').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"], interval: 10s, timeout: 3s, retries: 5, start_period: 20s }
    restart: unless-stopped

volumes: { db-data: {}, app-secrets: {} }
```
Rules:
- Adapt to stack: drop `db`/`migrate`/`backup`/`secrets-init` if no server DB (SQLite uses a named volume; `app` sets `APP_SECRETS_GENERATE: "1"` with rw `app-secrets`), drop `APP_ADMIN_TOKEN` if no auth.
- Every container non-root, one-shots included (`user: postgres` on `db`; no root `alpine` helpers; only `backup` writes `./backups`).
- Exactly one service gets `build:` per image tag (duplicate `build:` races with `image ... already exists`); siblings set `pull_policy: never`.
- If an existing `docker-compose.yml` must stay, put the new file in a subfolder (`standalone/compose.yaml`, `build: { context: .. }`) so `compose.yaml` doesn't hijack it.
- Escape `$` as `$$` in compose command strings. Build `DATABASE_URL` in entrypoint or support `DATABASE_URL_FILE` (never put passwords in compose).
- Default settings (`${APP_PORT:-3000}`); require `${VAR:?set VAR in .env}` only for mandatory external keys (prefer graceful degradation).
- Bind ports to `127.0.0.1` unless LAN/internet exposure was asked; publish no DB host port.
- Named volumes for all data (no code/single-file bind mounts); real healthchecks; retry loops in dependent one-shots (`docker compose restart` ignores `depends_on`).

### Ollama (only for local embeddings/generation)
```yaml
  ollama:
    image: alpine/ollama:0.34.4             # CPU-only (~130 MB vs 5.4 GB ollama/ollama); pin current tag
    volumes: [ollama-models:/root/.ollama]
    healthcheck: { test: ["CMD", "ollama", "list"], interval: 5s, timeout: 3s, retries: 20 }
  ollama-pull:
    image: alpine/ollama:0.34.4
    environment: { OLLAMA_HOST: "ollama:11434" }
    entrypoint: ["sh", "-c", "for i in $$(seq 60); do ollama pull nomic-embed-text && exit 0; sleep 2; done; exit 1"]
    depends_on: { ollama: { condition: service_healthy } }
```
Add `ollama-models: {}` to `volumes:`. Default `EMBED_URL=http://ollama:11434`; depend on `ollama-pull: service_completed_successfully`. Warn first start downloads hundreds of MB (`docker compose logs -f ollama-pull`). Use `ollama/ollama` only with NVIDIA/AMD GPU + generation model; on Mac (no Docker GPU), document `EMBED_URL=http://host.docker.internal:11434` with `extra_hosts: ["host.docker.internal:host-gateway"]`.

### Backups (when DB holds user data)
```yaml
  backup:
    image: pgvector/pgvector:pg16           # match db image for pg_dump parity
    environment: { PGHOST: db, PGUSER: app, PGDATABASE: app }
    entrypoint: ["sh", "-c", "export PGPASSWORD=$$(cat /run/app-secrets/POSTGRES_PASSWORD); while true; do pg_dump | gzip > /backups/app-$$(date +%F).sql.gz; find /backups -name '*.sql.gz' -mtime +7 -delete; sleep 86400; done"]
    volumes: [app-secrets:/run/app-secrets:ro, ./backups:/backups]
    depends_on: { db: { condition: service_healthy } }
    restart: unless-stopped
```
Restore (works in PowerShell without host gunzip): `docker compose cp backups/app-DATE.sql.gz db:/tmp/restore.sql.gz` then `docker compose exec -T db sh -c "gunzip -c /tmp/restore.sql.gz | psql -q -U app app"`.

### Also write
- `.env.example`: every setting and external key, one comment each, empty key values, **no quotes**.
- `.gitattributes`: `* text=auto eol=lf` (prevents Windows CRLF breaking scripts/env).
- `INSTALL.md` next to `compose.yaml` (for non-terminal users; link from README instead of duplicating; mark any command not run this session):
  1. **What you get**: one sentence + first-start disk/time cost.
  2. **Before you start**: Docker Desktop links (Windows/Mac) running; if private repo/images: `gh auth login`, `gh auth refresh -h github.com -s read:packages`, `gh auth token | docker login ghcr.io -u <github user> --password-stdin`.
  3. **Install**: numbered copy-paste commands showing both Windows PowerShell and Mac Terminal where they differ (never assume bash on Windows).
  4. **Check it works**: URL, expected response, how to read the admin token.
  5. **Connect it**: exact settings to connect Claude, a CLI, or a browser.
  6. **Everyday**: update, stop, start, back up, restore, uninstall (mark which deletes data).
  7. **If something goes wrong**: top 3 likely failures from this run & `references/containers-traps.md` (symptom -> fix) plus `docker compose logs <service>`.
- `.github/workflows/publish.yml` from `assets/publish.yml` (multi-arch `linux/amd64,linux/arm64` to ghcr.io on tag push; note `read:packages` PAT in README for private orgs).
- Optional `install.sh`: `docker compose pull --quiet app` then `up -d --wait --pull never`, else `up -d --wait --build` (avoids harmless registry `denied` warning; otherwise document it in `INSTALL.md`).

## 4. Verify on a clean copy (mandatory)

Commit on `dockerize`, then verify from a fresh clone (on Docker's disk, not `/tmp`):
```bash
P=dz-test-$(date +%s); export APP_IMAGE=$P:local APP_PORT=0
tmp=$(mktemp -d "$PWD/../$P.XXXX") && git clone -q --branch dockerize . "$tmp/app" && cd "$tmp/app"
docker compose -p $P up -d --build --wait --wait-timeout 600
docker compose -p $P ps -a                                     # one-shots exited 0
curl -fsS http://$(docker compose -p $P port app 3000)/health
docker compose -p $P exec -T app test -s /run/app-secrets/APP_ADMIN_TOKEN && echo token generated   # never print value
docker compose -p $P restart && docker wait $(docker compose -p $P ps -aq migrate)   # prints 0 before any `up`
docker compose -p $P up -d --wait                              # second start keeps secrets & data
for c in $(docker compose -p $P ps -aq); do docker inspect -f '{{.Name}} user={{.Config.User}}' $c; done   # all non-root
docker buildx build --platform linux/arm64 -t $P-arm . && docker image rm $P-arm
docker compose -p $P down -v && docker image rm $P:local && docker run --rm -v "$tmp:/t" alpine:3.20 rm -rf /t/app && rm -rf "$tmp"
```
**Shared-daemon guard rail:** remove ONLY your `-p` project and exact tags — never `docker system prune`, `builder prune`, or age-based deletes.
Then copy `assets/verify-matrix.yml` to `.github/workflows/`, fill `<placeholder>`s, ask before pushing, and watch with `gh run watch` (`ubuntu-latest`, `ubuntu-24.04-arm`, `windows-latest` LF + compose parse; Windows Docker Desktop stays a human check). Stub external keys in test clone `.env` or prove graceful failure.

## 5. When verification fails: fix, then teach the skill

Max 5 attempts per failure: read `docker compose -p $P logs <service>`, fix root cause in worktree, re-run step 4 from a fresh clone. For generic causes, append to `references/containers-traps.md` (or fix this file if it contradicted it) via a PR to this plugin's source repo (never edit installed cache; never record unreproduced/unverified traps). Stop after 5 failed attempts, leave worktree intact, and report exact error + attempts.

## 6. Report

- Step 1 verdict; files written, worktree path, branch name.
- Verification output (`ps -a`, health response, second-start, arm64).
- Traps added or skill lines changed.
- User-only steps: external keys, `docker login ghcr.io`, push, PR.
