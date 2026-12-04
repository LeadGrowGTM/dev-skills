# Traps

Reproduced and verified-fixed failures hit on real repos. Read before writing files. Append new entries at the bottom.

Format:
```
## <short symptom>
- Seen: <repo>, <YYYY-MM-DD>
- Symptom: <what the user or the test saw>
- Cause: <root cause>
- Fix: <what to write instead>
```

## Private CLIs install as stubs, stack still reports healthy
- Seen: a Node agent runtime with private CLIs, 2026-07-23; cause corrected 2026-09-30 (Compose 2.40.3)
- Symptom: build exits 0, `/health` 200, every private CLI prints "not installed" and exits 1.
- Cause: compose declared no build secret, so `--mount=type=secret,id=gh_token` got nothing and fell back to a stub.
- Fix: `build: { context: ., secrets: [gh_token] }` + top-level `secrets: { gh_token: { environment: GH_TOKEN } }`, run with `GH_TOKEN=$(gh auth token)`. Fail loudly when empty (`test -s /run/secrets/gh_token || exit 1`).

## Every API call returns 401 after `.env` edited on Windows
- Seen: a Node agent runtime with private CLIs, 2026-07
- Symptom: tokens look right, every authenticated call fails.
- Cause: CRLF leaves `\r` on each value.
- Fix: `.gitattributes` with `* text=auto eol=lf`; prefer generated secrets in `app-secrets` over `.env`.

## Quoted value in `.env` breaks the connection string
- Seen: a wiki app, 2026-07
- Symptom: Postgres fails with `host=base`.
- Cause: `docker run --env-file` keeps quotes literally.
- Fix: unquoted values in `.env` and `.env.example`.

## Changed `.env`, restart, nothing changes
- Seen: a wiki app, 2026-07
- Cause: `docker restart` does not re-read env.
- Fix: `docker compose up -d` recreates changed containers.

## Updated file ignored after deploy
- Seen: a Node + Postgres app, 2026-08
- Cause: single-file bind mount pins the old inode when replaced.
- Fix: bake file into the image or mount its directory.

## Copy of the engine never updates
- Seen: a Node + Postgres app, 2026-09
- Cause: compose mounted prebuilt `dist/` into generic `node:20-slim`, freezing each install.
- Fix: build app into its own published image; update via `docker compose pull && docker compose up -d`.

## Ollama image eats 5 GB of disk for a CPU embedder
- Seen: a Node + Postgres + Ollama app, 2026-09-30
- Symptom: first `up` pulls `ollama/ollama` and fails with `no space left on device`.
- Cause: `ollama/ollama` unpacks ~5.4 GB of CUDA/ROCm libraries.
- Fix: use `alpine/ollama:<tag>` (CPU-only, ~130 MB, amd64+arm64).

## `image ... already exists` when several services build one tag
- Seen: a Node + Postgres + Ollama app, 2026-09-30
- Symptom: `up --build` fails with `image "docker.io/library/<tag>": already exists` (containerd store).
- Cause: parallel services sharing `build:` and `image:` race to name the tag.
- Fix: `build:` on one service only; siblings reference `image:`.

## arm64 check fails with `exec format error`
- Seen: a Node + Postgres + Ollama app, 2026-09-30
- Symptom: `docker buildx build --platform linux/arm64` fails at first `RUN` with `exec format error`.
- Cause: no QEMU binfmt handler on host.
- Fix: for arch-independent output, `FROM --platform=$BUILDPLATFORM ... AS build` and no `RUN` in the final stage.

## Test cleanup `rm -rf` fails with Permission denied
- Seen: a Node + Postgres + Ollama app, 2026-09-30
- Cause: `backup` writes `./backups/*.sql.gz` as root via bind mount on Linux.
- Fix: remove through a container: `docker run --rm -v "$tmp:/t" alpine:3.20 rm -rf /t/app`.

## New `compose.yaml` hijacks the existing prod `docker-compose.yml`
- Seen: a Node + Postgres app, 2026-09-30
- Cause: `compose.yaml` wins over `docker-compose.yml` in the same folder.
- Fix: place new stack in a subfolder (`standalone/compose.yaml`, `build: { context: .. }`).

## Next.js dashboard on hosted Supabase looked like a candidate
- Seen: a Next.js dashboard, 2026-09-30
- Symptom: runs continuously, so it looked like a candidate.
- Cause: only dependencies were hosted Supabase and API keys; one shared instance already exists.
- Fix: hosted services reached only with a key do not count as dependencies (step 1); hand out the URL.

## Worker on the API image is unhealthy forever, `up --wait` fails
- Seen: a Python API + worker app, 2026-09-30
- Symptom: `api` healthy, `worker` `unhealthy` (`Failed to connect to localhost port 8770`).
- Cause: worker inherits API `HEALTHCHECK`; `healthcheck: { disable: true }` fails `up --wait` in Compose 2.40.
- Fix: give the worker its own real `healthcheck:` (e.g. DB query on its queue table).

## Template wants a local db, the repo documents a managed one
- Seen: a Python API + worker app, 2026-09-30
- Symptom: template adds local `db`/`migrate`/`backup`; repo uses managed Postgres with provider-specific extensions.
- Cause: schema requires managed extensions (`supabase_vault`, custom roles).
- Fix: documented repo decision wins: `DATABASE_URL` is an external key, no local DB services; test with an untracked override (`-f docker-compose.yml -f ../test-override.yaml`).

## arm64 and Windows cannot be proven on the dev box
- Seen: a Node + Postgres app, 2026-09-30
- Fix: ship `verify-matrix.yml` (step 4). Real arm64 runs in CI (~75 s); Windows Docker Desktop stays a human check.

## Private-repo token printed in the build log
- Seen: a Python API + worker app, 2026-09-30
- Symptom: `--progress plain` prints `RUN set -eu; [ -n "gho_..." ]` with the real token.
- Cause: BuildKit expands `ARG` values into printed step names.
- Fix: use a build secret (first trap). If builder only supports ARGs (Railway), read indirectly via `"$(printenv TOKEN)"` (0 occurrences in plain logs).

## PR carries someone's unpushed commits
- Seen: a Node + Postgres app, 2026-09-30 (and a plugin repo)
- Symptom: PR included unrelated local commits and conflicts.
- Cause: worktree branched from local HEAD ahead of `origin/main`.
- Fix: `git fetch` and branch from `origin/<default>` (step 2).

## Root `secrets-init` breaks "every container non-root"
- Seen: a Python reply app and a Node enrichment API, 2026-10-19
- Cause: `alpine` one-shot ran as root to populate secrets volume.
- Fix: app image owns `/run/app-secrets` (`COPY --chown`), entrypoint generates missing secrets only when `APP_SECRETS_GENERATE=1`; `db` runs `user: postgres`.

## `Warning ... error from registry: denied` before every build
- Seen: a Python reply app and an LLM runtime, 2026-10-19
- Symptom: unauthenticated user sees pull error; siblings without `build:` (`migrate`) fail with `pull access denied`.
- Cause: compose pulls `image:` first and falls back to `build:` only where `build:` is set.
- Fix: `pull_policy: never` on siblings; optional `install.sh` or document the harmless warning in `INSTALL.md`.

## `:latest` never published on a tag push
- Seen: a Python reply app and a Node enrichment API, 2026-10-19
- Cause: `enable={{is_default_branch}}` in `docker/metadata-action` is false on tag refs.
- Fix: `enable=${{ startsWith(github.ref, 'refs/tags/v') }}` with `flavor: latest=false` in `assets/publish.yml`.

## `docker login ghcr.io` with `gh auth token` gets `denied`
- Seen: an agent-crew stack, 2026-10-19
- Cause: `gh auth login` omits `read:packages`.
- Fix: run `gh auth refresh -h github.com -s read:packages` before `gh auth token | docker login ghcr.io -u <user> --password-stdin`.

## Run lock never released after a crash
- Seen: an LLM runtime and an agent-crew stack, 2026-10-19
- Symptom: resume refuses forever with "already running".
- Cause: container server is PID 1 on every start, so PID-based lock looks alive.
- Fix: use kernel `flock` or clear lock files in the entrypoint at start (one container per volume).

## workerd/wrangler image: TLS fails, state dir unwritable, healthcheck fills disk
- Seen: a self-hosted MCP Worker, 2026-10-19
- Cause: slim base lacks `ca-certificates`; `--persist-to` dir not chowned; MCP `initialize` healthcheck writes ~1 MB DO state per tick.
- Fix: install `ca-certificates`, chown persist dir in Dockerfile, healthcheck a plain HTTP route opening no MCP session.

## `migrate` exits 1 after `docker compose restart`
- Seen: a Node + Postgres app, 2026-10-19
- Symptom: `ENOTFOUND`/`ECONNREFUSED` in migrate logs after restart.
- Cause: `depends_on` only gates `up`, not `restart`.
- Fix: retry loop in `migrate` (and `ollama-pull`), verified via `docker compose restart && docker wait` before any `up`.

## Every Actions job fails at once with a billing message
- Seen: one GitHub org, 2026-10-19
- Cause: GitHub-hosted Actions blocked org-wide by billing.
- Fix: swap `runs-on` labels in both assets to a third-party runner app; Windows stays LF + compose parse.

## Parallel tests break each other
- Seen: several dockerize runs on one daemon, 2026-10-19
- Symptom: sibling tests lose containers/images mid-run.
- Cause: global `prune` or age-based cleanup wipes other lanes; `/tmp` is tmpfs off Docker's disk.
- Fix: test on Docker's disk with unique `-p` project & image tags; delete only those, never `prune`.
