# Card Reader

Card Reader is a monorepo for importing, parsing, reviewing, and browsing card data.
It combines a Django API, a shared Python domain layer, an OCR/parser worker, a Vue web app, and
supporting project automation.

# Feature tracker

https://trello.com/b/sCM4JM5V/cards

## What is in this repo

- `frontend`: Vue 3 + Vite frontend for cards, Player decks, Evil Encounters, Playtester, imports, review, settings, and auth
- `services/core`: shared Django models, migrations, repositories, services, settings, and storage
- `services/api`: Django + DRF API service
- `services/parser`: background OCR/parser worker
- `services/integration`: integration tests across API, parser, and core
- `scripts`: project-specific maintenance and development automation

## Stack

- Monorepo: `pnpm` workspaces + `turbo`
- Frontend: Vue 3, Vite, TypeScript
- Backend: Django, Django REST Framework
- Python tooling: `uv`, `pytest`, `ruff`, `mypy`
- OCR/CV: PaddleOCR, PaddleX, OpenCV
- Default persistence: SQLite

## Prerequisites

- [Node.js 22.22.2+ on 22.x, 24.15+ on 24.x, or 26+](https://nodejs.org/en/download)
- [`pnpm` 10.34.10](https://pnpm.io/installation)
- Python 3.12 or 3.13 (`.python-version` pins development to 3.12)
- [`uv` 0.13.15 or newer](https://docs.astral.sh/uv/getting-started/installation/) for Python and workspace dependency management
- [Docker](https://docs.docker.com/get-started/get-docker/) is optional and only needed for container workflows

These are system tools. `pnpm bootstrap:dev` installs the JavaScript and Python project dependencies
after they are available. Check the installed tools and versions before bootstrapping:

```bash
pnpm preflight
```

Native full-workspace development is supported on Windows x86_64, Linux x86_64, and Apple Silicon
macOS. PaddlePaddle does not provide every OS/architecture combination used by the parser. On Intel
macOS or ARM Linux, run the Python services with Docker Compose and the frontend separately instead
of using `pnpm setup:deps` and `pnpm dev`; ARM Linux hosts must have amd64 container emulation enabled.
On those platforms, `pnpm preflight` requires Docker and Docker Compose and prints the supported
split-development workflow instead of directing you to the unsupported native bootstrap. On
unsupported non-x64 hosts, it also runs `alpine:3.21` once as `linux/amd64` to verify that Docker is
running with binfmt/QEMU emulation; Docker may pull that small probe image on the first check.

## Quick Start

For a new checkout, sign in with a staff account or an account assigned the Developer role, open
**Settings → Developer Data**, generate a bootstrap code, then run:

```bash
pnpm bootstrap:dev
```

The command installs dependencies, migrates an empty local database, downloads and verifies the
bundle pinned by `dev-data.lock.json`, imports its records and media, prompts for local admin
credentials, and runs a readiness check.

Offline onboarding, reset behavior, and staff publication are documented in
[Developer data](docs/developer-data.md).

Start the default development stack:

```bash
pnpm dev
```

That starts:

- the API
- the parser worker
- the developer-data builder worker
- the TTS card-sheet renderer worker
- the web app

## Local Development

Useful commands from the repo root:

```bash
pnpm setup:deps
pnpm bootstrap:dev
pnpm bootstrap:dev:reset
pnpm deps:js
pnpm deps:py
pnpm dev
pnpm dev:all
pnpm lint
pnpm typecheck
pnpm test
pnpm check
```

Targeted commands:

```bash
pnpm --filter @card-reader/web dev
pnpm --filter @card-reader/api dev
pnpm --filter @card-reader/parser dev
pnpm --filter @card-reader/integration test
pnpm --filter @card-reader/core lint
```

Benchmark gallery pages and deck loading with disposable seeded SQLite data:

```bash
uv run --package card-reader-api python scripts/benchmark-loading.py --output .tmp/loading.json
```

The benchmark migrates a temporary database under `.tmp/codex/`, seeds 3,000 cards
with three versions each and 120 overlapping decks, and measures rendered API
views after a warmup. It records median/p95 latency, query counts, SQL plans, and
response hashes. It excludes HTTP, session middleware, and image transfer; the
synthetic timings are comparison measurements, not production latency promises.
Use `--cards`, `--decks`, `--snapshot-bytes`, and `--repeats` to vary the workload.
Add `--encounters 120` to seed and measure Encounter detail, public/staff lists,
and the boss picker; use `--scenario-prefix encounter` to measure only those cases.
Use `--source-root <baseline-checkout>` to measure another checkout with the same
fixture, then `--compare <baseline-report.json>` to require identical response
hashes. Keep reports under `.tmp/`; the benchmark never uses the configured app
database or storage and removes its temporary database when finished.

## Python Workspace

Python services use one shared workspace environment at the repo root.

- Sync everything: `pnpm deps:py`
- The shared virtualenv lives at `.venv/`

When you need to run a specific Python package directly:

```bash
uv run --project . --package card-reader-api python services/api/manage.py check
uv run --project . --package card-reader-parser python -m card_reader_parser.main
```

## Documentation

Feature guides, operational documentation, and technical references are indexed in
[docs/README.md](docs/README.md).

Claude Code loads [CLAUDE.md](CLAUDE.md), which imports the shared project instructions
and documentation index. All repository skills have discovery wrappers under
`.claude/skills/`; their full instructions remain in `.codex/skills/`. For example,
use `/card-reader-frontend` in Claude Code for frontend work. When maintaining a
skill, keep its Claude wrapper's name, description, and link aligned with the canonical skill.

## Configuration

Runtime configuration is provided through `CARD_READER_*` environment variables.

For Docker or production-style local runs:

```bash
cp .env.example .env
```

Important settings in `./.env.example`:

- `CARD_READER_DJANGO_SECRET_KEY`
- `CARD_READER_ALLOWED_HOSTS`
- `CARD_READER_CSRF_TRUSTED_ORIGINS`
- `CARD_READER_CORS_ORIGINS`
- `CARD_READER_APP_DATA_DIR`
- `CARD_READER_PUBLIC_APP_DATA_DIR`
- `CARD_READER_DATABASE_PATH`
- `CARD_READER_PARSER_PLATFORM`

## Auth Model

Auth is always enabled.

- Player, Evil, and Neutral card data, groups, generations, embedded payloads, and direct assets
  are public. Pool-partitioned TTS sheet images are public derived artifacts.
- Public deck detail and deck TTS export are available to any viewer who can access the deck
- Authenticated users own community Encounters; staff manage all records and control Official
  status. Valid public/unlisted records support shared detail access; public records also appear
  in the library. TTS exports authorize by owner, staff, or public/unlisted visibility and validate
  only the requested board; see [Encounters](docs/encounters.md)
- Deck building, Playtester, deck TTS eligibility, and developer-data publication remain
  Player-only product contracts rather than card-visibility permissions
- Import jobs, review, administrative settings APIs, catalog, templates, CSV exports, and gallery/content-version
  TTS exports require a staff user
- Developer-data metadata, direct downloads, and bootstrap-code creation require an active staff
  account or an active account assigned the Developer role
- Maintenance endpoints require a superuser

Create the first administrator for a fresh installation explicitly:

```bash
uv run --project . --package card-reader-api python services/api/manage.py createsuperuser
```

## Docker

Start the API and parser with Docker Compose:

```bash
docker compose up -d --build
```

Current container behavior:

- `api`: runs migrations, then starts Gunicorn
- `parser`: starts the background parser and waits for the API health check
- `developer-data-builder`: processes queued staff builds outside Gunicorn
- `tts-sheet-renderer`: processes the durable TTS card-sheet render queue

The API and all three workers share bind-mounted deployment storage at `/var/lib/card-reader`.
The parser defaults to a `linux/amd64` container so the same locked PaddlePaddle build works on
x86_64 hosts and through Docker Desktop emulation on Apple Silicon.

The default Compose file preserves the deployment contract: `CARD_READER_APP_DATA_DIR` and
`CARD_READER_PUBLIC_APP_DATA_DIR` select the host directories that are bind-mounted into the
containers. Existing deployments can continue using the normal command unchanged.

For a local Docker Desktop run where host paths should not be configured, use the local override.
It replaces the bind mounts with the Docker-managed `card_reader_data` volume and requires Docker
Compose 2.24.4 or newer:

```bash
docker compose -f docker-compose.yml -f docker-compose.local.yml up -d --build
```

Health check:

```bash
curl http://127.0.0.1:8000/health
```

### Production releases

Successful `master` CI runs with application or deployment changes publish commit-addressed API and
parser images to GHCR and package the frontend, Compose definition, backup scripts, and exact image
digests as one release artifact. Documentation-only pushes still run CI but skip release publication
and production deployment. If documentation lands while a preceding release is building, that
release remains eligible to deploy.
Production deployment uses:

- repository variable `AUTO_DEPLOY_ENABLED=false`
- `production` environment variables `DEPLOY_HOST` and `DEPLOY_USER=deployer`
- `production` environment secrets `DEPLOY_SSH_PRIVATE_KEY` and `DEPLOY_KNOWN_HOSTS`

A manual workflow run from `master` deploys even while automatic deployment is disabled. After the
first release is verified, setting `AUTO_DEPLOY_ENABLED=true` deploys each successful deployable
`master` push.
Runtime application secrets stay in the server-managed env file and are not stored in GitHub.

Staff can monitor parser, developer-data, and TTS worker heartbeats plus recent queue activity from
the `/operations` page. Import creation and active import cancellation live at `/imports`.

### Health and operational logs

`GET /internal/monitoring` returns the version-1 operational summary used by host
collectors. Set `CARD_READER_MONITORING_TOKEN` to a dedicated random URL-safe
credential (32–128 characters); an unset token disables access. Send it as a bearer
header. This endpoint does not use staff sessions, update user activity or write
application data. Keep it private at the reverse proxy. Public `/health` and the
staff operations API retain their existing behaviour.

The summary includes the release revision, observation time, database availability
and three worker pools with original heartbeat timestamps, activity, instance
counts and normalized queue counts. Idle workers with empty queues are healthy;
historical failed jobs are informational. A database failure returns HTTP 200 with
`database=unavailable` and `workers=null`. Diagnostic reads have a 500 ms lock
wait and a three-second query execution budget. Work identifiers, usernames,
paths and job contents are excluded.

Shared Python logging writes one JSON record per stdout line with UTC timestamp,
level, logger and message, including exception text. Django, the parser and
management-command workers share this configuration. Gunicorn/runtime output
remains available on stdout/stderr. The application no longer opens the shared
`api.log`; retain existing files while draining any older collector.

`docker-compose.yml` uses the per-container
`CARD_READER_LOG_DRIVER` setting (default `json-file`, production `journald`).
Changing the driver requires recreating the containers. A host journal collector
can allowlist the four container names and ship to a remote log store without
Docker socket access. Stable service labels are `api`, `parser`,
`developer-data-builder` and `tts-sheet-renderer`, with `project=card-reader`.
Collectors, dashboards and remote storage are optional consumers: application
processing has no dependency on their availability.

## Storage

Default storage locations:

- local development: `storage/`
- default Docker deployment: the host paths configured through `CARD_READER_APP_DATA_DIR` and
  `CARD_READER_PUBLIC_APP_DATA_DIR`
- local Docker override: the `card_reader_data` volume mounted at `/var/lib/card-reader`

Containers use `/var/lib/card-reader` consistently. The host-path settings affect bind-mount
sources; native processes can also use `CARD_READER_APP_DATA_DIR` to select their storage root.
