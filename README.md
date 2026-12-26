# 📺 csl-slicer-console

[![Release](https://img.shields.io/github/v/release/jj358mhz/csl-slicer-console?label=release&color=ec1e79)](https://github.com/jj358mhz/csl-slicer-console/releases/latest)

Multi-user web console for controlling Uplynk CSL ingest slicers. Replaces
the single-user Python CLI with a browser-based, multi-tenant admin surface —
per-user slicer assignments, JWT-authenticated auto-discovery, HTMX-driven
control buttons, and full audit trails.

## 🌟 Highlights

- 🔐 **Auth & multi-tenancy** — email + argon2 passwords, Flask-Login
  sessions, CSRF protection, admin vs regular users. Admins see all active
  slicers; regular users see only the slicers assigned to them.
- 🏢 **Uplynk account management** — admins register workspaces with two
  credential types, stored **Fernet-encrypted** at rest:
    - **Legacy API key** — CSL slicer control (SHA1-signed requests)
    - **Scoped API Key** *(optional)* — upload the `.env` file from Uplynk's
      Scoped API Keys page. Used for v4 API discovery via ES256-signed JWTs
      sent in `X-Auth-Uplynk-Jwt`.
- 🔍 **Auto-discovery + fallback** — one-click Sync populates slicers from
  `/api/v4/ingest/cloud-slicers/live/slicers`. Manual slicer CRUD available
  for accounts without a scoped key.
- ⭐ **Stars and filter** — star slicers (per user) to list them first in
  their workspace, above a gold rule; filter cards by id, description,
  region or protocol as you type.
- 🎛️ **HTMX dashboard** — slicers grouped by workspace with live state
  pills (Slicing / AdBreak / Blackout / Initializing / Stopped; Slicing,
  Blackout, Initializing and Stopping pulse, and a starting or stopping slicer
  refreshes every second, with a state timeline and dwell times in the
  Start / Stop / Blackout / Content Start result) and a live thumbnail
  preview next to each name so you can confirm a slicer is actually
  receiving video at a glance. Six color-coded action buttons per card
  (Blackout matches its purple state pill; Start / Content Start green;
  Stop red), inline JSON results, no page reload. Start / Stop /
  Content Start / Blackout ask for confirmation first (skipped in dry-run). **Collapsible workspace sections** with
  per-workspace persistence, sticky chip nav for jumping between
  workspaces, and slicer counts per section.
- ⚙️ **Slicer config panel** — a Config toggle on each card shows the
  slicer's configuration (protocol, region, version, encoding profile,
  plugin, streaming / API URLs and passphrase with copy buttons, and the
  `key: value` settings as a table). Captured once each time the slicer
  starts (including a re-initialize) and stored encrypted, so it's never
  re-queried during a run; a **Refresh** button pulls it on demand. After a
  stop it stays visible, marked "From last run".
- 🛠️ **Slicer Updates** — an admin-only tab that changes slicer version,
  configuration, encoding profile and optionally plugin, on one slicer or a
  batch. Reads current settings from Uplynk, shows a diff to review, asks
  before restarting running slicers, applies only the lines you edit in a batch
  so each slicer keeps its own settings, and explains each result's HTTP status with a retry. Needs a key
  with `video.services.ingest.slicer.cloudslicer.live:write`; accounts without
  it get a warning.
- ⇄ **Failover group monitoring** — each slicer in a Live Slicer failover
  group shows its role (Active, Standby #n, Unhealthy, Disabled, or On slate),
  and the **Failover** page lists every group's members, mode, encoding,
  channels and last failover. Failovers are written to *Admin Activity*. Polled
  once per `FAILOVER_POLL_INTERVAL` per account with the account's legacy key.
- ✅ **Batch operations** — checkbox per card, section select-all, floating
  action bar, parallel fire against selected slicers, confirmation modal
  for state-changing actions, even on a single selected slicer.
- 🧪 **Dry-run mode** — dashboard toggle skips the real API call but writes
  an audit event so you can rehearse safely.
- 📜 **Two audit trails** —
    - *Slicer Control*: every `/blackout`, `/content_start`, `/state`,
      `/status` attempt with actor, status code, and response snippet.
    - *Admin Activity*: every user CRUD, account CRUD, slicer CRUD, and sync
      event, plus failovers seen in Uplynk.
- 🎨 **Uplynk-inspired UI** — dark near-black surfaces, magenta (`#ec1e79`)
  accent, semantic state colors. Design language shared with
  `scte-plugin-generator` for a unified Utility Pi look.

## 🚀 Live Deployment

Deployed on the homelab Utility Pi and fronted by Caddy at **[csl.telcomjj.com](https://csl.telcomjj.com)** *(LAN
only)*.

## 🏗️ Architecture

| Layer            | Tech                                                     |
|------------------|----------------------------------------------------------|
| Web framework    | Flask 3 + Jinja2                                         |
| ORM & migrations | SQLAlchemy 2 + Alembic                                   |
| Auth             | Flask-Login + Flask-WTF (CSRF) + argon2                  |
| Database         | SQLite (single-file, volume-mounted)                     |
| Frontend         | Server-rendered HTML + HTMX (no build step)              |
| Crypto           | `cryptography` (Fernet at rest, ES256 JWT for Uplynk v4) |
| WSGI server      | gunicorn                                                 |
| Runtime          | Python 3.12 in a slim Debian container                   |
| Package manager  | [uv](https://docs.astral.sh/uv/)                         |
| Reverse proxy    | Caddy (in the homelab-utility stack) with Cloudflare TLS |
| Orchestration    | Portainer-managed Docker Compose stack                   |

## 🗂️ Data model

| Table             | Purpose                                                   |
|-------------------|-----------------------------------------------------------|
| `users`           | Login accounts (admin flag, active flag)                  |
| `uplynk_accounts` | Workspaces + encrypted credentials                        |
| `slicers`         | Discovered or manually-added slicers + captured config    |
| `user_slicers`    | Many-to-many: which users control which slicers           |
| `audit_events`    | Slicer control history (per-user history + admin filters) |
| `admin_events`    | User / account / slicer CRUD + sync events                |

## 🧑‍💻 Developing on this repo

Prerequisites: Docker Desktop, [uv](https://docs.astral.sh/uv/), Python 3.12.

```bash
git clone git@github.com:jj358mhz/csl-slicer-console.git
cd csl-slicer-console

# Install deps (creates .venv/, writes uv.lock)
uv sync

# Copy env template and fill in real secrets
cp .env.example .env
uv run python -c "import secrets; print(secrets.token_urlsafe(32))"   # SECRET_KEY
uv run python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"  # FERNET_KEY

# Start (dev overlay runs migrations, hot-reloads code + runs Flask in debug)
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build

# Hit the app at http://localhost:5050
curl http://localhost:5050/health
```

Run tests on the host (dev deps aren't installed in the container):

```bash
uv run pytest -v
```

Lint & format:

```bash
uv run ruff check .
uv run ruff format .
```

## 🏠 Running your own instance

Want to self-host this for your own team — no Caddy, no Portainer, no
dependency on the author's `auth-net` homelab network? Use the
`docker-compose.local.yml` overlay, which publishes the port directly on a
plain bridge network instead.

Prerequisite: **Docker only** — this path doesn't need `uv` or a host
Python install (those are only for the dev workflow above). Secrets get
generated from the built image itself.

```bash
git clone https://github.com/jj358mhz/csl-slicer-console.git
cd csl-slicer-console
cp .env.example .env

# Build once, then generate secrets from that image
docker build -t csl-slicer-console:local .
docker run --rm --entrypoint python csl-slicer-console:local -c "import secrets; print(secrets.token_urlsafe(32))"   # SECRET_KEY
docker run --rm --entrypoint python csl-slicer-console:local -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"  # FERNET_KEY
# Paste both into .env, along with your own BOOTSTRAP_ADMIN_EMAIL / BOOTSTRAP_ADMIN_PASSWORD

docker compose -f docker-compose.yml -f docker-compose.local.yml up -d --build

curl http://localhost:5050/health
```

Log in at `http://localhost:5050` with the bootstrap admin credentials from
`.env` (only used on first run, while the `users` table is empty). The
environment variables are the same ones documented in **Production
deployment** below; reset an admin password with the same `docker exec`
one-liner shown there.

Every `docker compose` command for this instance needs both `-f` flags,
including `stop`, `down` and `logs`. Without them, Compose uses the
production `docker-compose.yml` on its own, which publishes no port (so
`curl` says *Couldn't connect to server*) and needs the external `auth-net`
network.

### Linking a local player

To get "▶ Player" links and channel health badges from a
[player-test-harness](https://github.com/jj358mhz/player-test-harness)
running from its own local overlay on the same machine, add to `.env`:

```bash
PLAYER_BASE_URL=http://localhost:5051              # links your browser follows
PLAYER_API_URL=http://host.docker.internal:5051    # where this container reaches the player
PLAYER_API_TOKEN=<token>                           # the player's CSL_API_TOKEN, same value
```

Inside the container, `localhost` is the container itself, and the two
overlays put each app on its own Docker network, so the console reaches the
player through the port it publishes on the host (5051, or the player's
`WEB_PORT`). The overlay maps `host.docker.internal` to the host on Linux
too. Generate the token once and set it on both sides: here as
`PLAYER_API_TOKEN`, in the player's `.env` as `CSL_API_TOKEN`, with
`CSL_API_URL=http://host.docker.internal:5050`. Then restart each app from
its own folder so it reads the new `.env`:

```bash
docker compose -f docker-compose.yml -f docker-compose.local.yml up -d
```

Want your own domain and TLS? Put the container behind your own reverse
proxy (Caddy, nginx, Traefik, ...) — the overlay just gets you a working
instance reachable at `http://localhost:5050`; exposing it beyond your LAN
is up to you.

## 🚢 Production deployment

Runs as a Portainer-managed stack pulling directly from this repo:

- **Stack name:** `csl-slicer-console`
- **Build method:** Repository (Portainer polls `main`)
- **Compose path:** `docker-compose.yml`
- **Compose working dir:** `/data/compose/<stack-id>` on the Pi
- **Network:** `auth-net` (shared with Caddy) — no host port publish

### Environment variables

Set via Portainer's **Advanced mode** env editor (Stack → Editor → Environment variables). Stored in Portainer, never
committed to Git.

| Variable                   | Purpose                                                    |
|----------------------------|------------------------------------------------------------|
| `SECRET_KEY`               | Signs Flask session cookies                                |
| `FERNET_KEY`               | Encrypts Uplynk API keys at rest                           |
| `BOOTSTRAP_ADMIN_EMAIL`    | First-run admin login                                      |
| `BOOTSTRAP_ADMIN_PASSWORD` | First-run admin password                                   |
| `LOG_LEVEL`                | `info` / `debug` / `warning`                               |
| `GUNICORN_WORKERS`         | Worker count (default 3)                                   |
| `UPLYNK_API_BASE`          | Uplynk v4 API base (default `https://services.uplynk.com`) |
| `DISCOVERY_SYNC_INTERVAL`  | Auto-sync interval in minutes (0 = disabled)               |
| `FAILOVER_POLL_INTERVAL`   | Seconds between failover group fetches per account (0 = off) |
| `PLAYER_BASE_URL`          | player-test-harness URL for "▶ Player" links (optional)    |
| `PLAYER_API_TOKEN`         | Token the player sends to read slicer settings (optional)  |
| `PLAYER_API_URL`           | Player URL for channel health badges (default `PLAYER_BASE_URL`) |
| `AUTHENTIK_GATE_SECRET`    | Secret Caddy sends with Authentik's user, for single sign-on (optional) |

Bootstrap only runs when the `users` table is empty; subsequent env-var
changes to `BOOTSTRAP_ADMIN_*` are ignored. Reset an admin password
in-place with:

```bash
docker exec csl-slicer-console python -c "
from app import create_app; from app.auth.passwords import hash_password
from app.models import db, User
app = create_app()
with app.app_context():
    u = db.session.query(User).filter_by(email='YOUR_EMAIL').one()
    u.password_hash = hash_password('NEW_PASSWORD')
    db.session.commit()
"
```

### Caddy routing

In `homelab-utility/caddy/Caddyfile`:

```caddy
csl.telcomjj.com {
	import cf_tls
	import authentik_gate
	reverse_proxy csl-slicer-console:5000
	import security_headers
	log { output file /data/logs/csl.log { roll_size 10mb roll_keep 5 } format json }
}
```

`authentik_gate` puts Authentik's forward auth in front of the console (see
`homelab-utility`'s Caddy and Authentik READMEs). With `AUTHENTIK_GATE_SECRET`
set to the same value in both places, Caddy also sends that secret and the
signed-in user's email, and the console signs in the account with that email.
Signing out of the console then signs out of Authentik too. An Authentik user
with no console account gets the normal login page, with a note.

## ⚙️ CI/CD

GitHub Actions runs on every push:

- **`.github/workflows/ci.yml`** — `ruff check` + `ruff format --check` +
  `pytest` on every PR and non-main push.
- **`.github/workflows/deploy.yml`** — on push to `main`, on `v*` tags, and
  on demand. Portainer is the only thing that deploys the console:
  1. **Build:** on GitHub's arm64 runner, pushed to
     `ghcr.io/jj358mhz/csl-slicer-console` as `:latest`, `:sha-<short>`, and
     `:<version>` on tags.
  2. **Deploy:** joins the tailnet (Tailscale, ephemeral `tag:ci` node) and
     SSHes into the Utility Pi on port 22, the only port the tailnet policy
     allows CI (no inbound port at home). On the Pi it calls the Portainer
     stack's webhook on `localhost:9443`. Portainer pulls the repo and the
     image (`pull_policy: always`) and recreates the container. The step waits
     until the container reports this build's commit and version and is
     healthy, then prunes old images.

  The Portainer stack (`csl-slicer-console`, Git-backed on this repo's
  `docker-compose.yml`) has the webhook, **re-pull image** and **force
  redeployment** on (a tag push has the same commit as the merge before it),
  and polling off (a poll could redeploy before the new image is pushed). Its
  environment variables hold the secrets. Never run `docker compose up
  --build` on the Pi.
- **Version badge** — the build bakes `git describe --tags --always` into the
  image (`APP_VERSION`), surfaced as a magenta pill in the top nav so you can
  see at a glance which release (or unreleased main commit) is running.

Secrets required for `deploy.yml`: `PORTAINER_WEBHOOK_ID` (the ID at the end
of the stack's webhook URL), `TS_OAUTH_CLIENT_ID` and `TS_OAUTH_SECRET`
(the Tailscale OAuth client, `tag:ci`; 1Password "Tailscale OAuth - GitHub
deploys"), `DEPLOY_HOST` (the Pi's tailnet address), `DEPLOY_USER` and
`DEPLOY_SSH_KEY` (dedicated deploy keypair; public half in ansible-homelab
`deploy_ssh_keys/ci_keys/`, installed on the Pi only).

## 🧪 Test coverage (95 tests)

- **`test_crypto.py`** — Fernet round-trip, key masking, error paths
- **`test_bootstrap.py`** — admin creation, idempotence
- **`test_auth.py`** — login/logout, session redirects, invalid creds
- **`test_scoped_env.py`** — Uplynk `.env` file parser
- **`test_discovery.py`** — JWT signing (ES256), XAuth header, 401/403
  handling
- **`test_sync.py`** — slicer upsert, deactivation, manual-slicer guardrail
- **`test_admin_accounts.py`** — Uplynk account CRUD with file uploads
- **`test_admin_users.py`** — user CRUD, self-protection, slicer assignment
- **`test_admin_slicers.py`** — manual slicer entry fallback
- **`test_admin_events.py`** — admin activity logging
- **`test_csl.py`** — SHA1 signing, response parsing, summary formatting
- **`test_slicer_service.py`** — authorization, audit logging, dry-run
- **`test_slicer_routes.py`** — HTMX endpoint, per-user isolation
- **`test_audit_log.py`** — admin filters, per-user history, XSS-safe render

## 📁 Repo layout

```
csl-slicer-console/
├── app/
│   ├── __init__.py             # Flask app factory
│   ├── config.py               # Config (env vars, instance-based)
│   ├── models.py               # SQLAlchemy models
│   ├── bootstrap.py            # First-run admin creation
│   ├── crypto.py               # Fernet helpers
│   ├── admin/                  # Admin CRUD + slicer assignment + audit UI
│   ├── auth/                   # Login / logout / password hashing
│   ├── main/                   # Dashboard + per-user history
│   ├── slicers/                # HTMX control endpoints
│   ├── uplynk/
│   │   ├── csl.py              # CSL SHA1 slicer control client
│   │   ├── discovery.py        # v4 API JWT client
│   │   ├── scoped_env.py       # .env file parser
│   │   └── sync.py             # Discovery → DB upsert
│   ├── static/css/app.css      # Uplynk-inspired dark theme
│   └── templates/              # Jinja2 templates
├── migrations/                 # Alembic
├── tests/                      # Pytest suite
├── .github/workflows/          # CI + deploy
├── docker-compose.yml          # Production stack
├── docker-compose.dev.yml      # Local dev overlay (hot-reload)
├── docker-compose.local.yml    # Self-host overlay (no auth-net/Caddy dep)
├── Dockerfile                  # Multi-stage build (uv → runtime)
├── entrypoint.sh               # Runs migrations then gunicorn
├── gunicorn.conf.py
└── pyproject.toml              # Deps + ruff config
```

## 📄 License

MIT