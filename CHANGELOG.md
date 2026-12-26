# Changelog

All notable changes to **csl-slicer-console** are documented here.
The format loosely follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.26.1] - 2026-12-25

### 🧹 Changed
- Portainer now deploys the console. GitHub Actions builds the arm64 image
  (version baked in) and pushes it to `ghcr.io/jj358mhz/csl-slicer-console`,
  then calls the Portainer stack's webhook from the Pi and waits for the new
  commit and version to be running and healthy. The stack runs the published
  image (`pull_policy: always`); `build:` lives only in the local and dev
  overlays, so nothing is built on the Pi. Before, the workflow ran `docker
  compose up --build` from `~/git` on the Pi, and Portainer's own copy of the
  stack fell 69 commits behind; on 2026-12-25 starting the stack from Portainer
  rebuilt the image from that copy, and the app crash-looped because its
  migrations didn't include the database's revision.

## [1.26.0] - 2026-12-04

### ✨ Added
- **Workspace navigation on the Failover page.** It now has the dashboard's
  sticky workspace chips, with a group count for each account, and collapsible
  account sections with Collapse all / Expand all. Collapse state is saved
  separately from the dashboard's. Section headers show ⛔ on-slate,
  ▲ no-standby and fetch-error badges, so a collapsed section still shows
  trouble. A **Refresh** button, in the dashboard's Sync position, fetches that
  account's groups from Uplynk now, at most once every 5 s. The members table
  scrolls sideways on narrow screens.
  ([#93](https://github.com/jj358mhz/csl-slicer-console/issues/93))

## [1.25.1] - 2026-12-04

### 🐛 Fixed
- **The header nav no longer breaks into stacked words.** The Failover link
  added in 1.25.0 pushed the admin nav past the header's width, so items like
  "My History" and "Sign out" wrapped inside themselves. Items now stay on one
  line, the signed-in email moves to the Sign out button's tooltip so the admin
  nav fits on one row, and if space still runs out, whole items wrap to a
  second line.
  ([#91](https://github.com/jj358mhz/csl-slicer-console/issues/91))

## [1.25.0] - 2026-12-03

### ✨ Added
- **Failover group monitoring (read-only).** A slicer in a Live Slicer failover
  group shows a chip next to its name with its role: ⇄ Active, Standby #n,
  Unhealthy (with the time it's ineligible until) or Disabled. Every member's
  card shows ⛔ On slate when the group is switched to slate. A new **Failover**
  page lists each group with its active slicer, mode, auto failback, hot/warm
  encoding, channels, last failover and members (slicers outside the console
  are marked external), and warns when a group has no healthy standby. Admins
  see every group; other users see the groups that include their slicers.
  ([#89](https://github.com/jj358mhz/csl-slicer-console/issues/89))
- **Failovers in the audit log.** When the active slicer changes, the group goes
  to slate, or a failover happens and reverts between polls, Admin Activity gets
  a `failover` event with the actor *(Uplynk)*.
- **`FAILOVER_POLL_INTERVAL`** (seconds, default 30, 0 = off). The dashboard's
  account poll fetches `GET /api/v4/failover-groups` at most once per interval
  per account, however many people are watching. The call uses Uplynk's classic
  v4 signing with the account's workspace ID and legacy API key, so no new
  credentials are needed.

## [1.24.2] - 2026-11-09

### 📚 Docs
- **Linking a local player.** *Running your own instance* now shows the `.env`
  lines that connect a self-hosted console to a player-test-harness on the same
  machine, and notes that every `docker compose` command needs both `-f` flags.
  `.env.example` gets the matching local `PLAYER_API_URL`.
  ([#87](https://github.com/jj358mhz/csl-slicer-console/issues/87))

### 💄 Changed
- **`docker-compose.local.yml` maps `host.docker.internal` to the host**, so a
  local console can reach a local player on Docker Engine for Linux as well as
  Docker Desktop.

## [1.24.1] - 2026-11-07

### 🐛 Fixed
- **The web app manifest loads behind the Authentik gate.** Browsers fetch it
  without cookies unless asked, so the gate turned it away and an installed
  console lost its name and icon. The manifest link now asks for credentials.

## [1.24.0] - 2026-11-07

### ✨ Added
- **Single sign-on through Authentik.** Behind the Authentik forward-auth gate in
  Caddy, the console signs in the account matching your Authentik email, so there's
  no second login. It only trusts that email when the request also carries
  `AUTHENTIK_GATE_SECRET`, which only Caddy sends. Signing out of the console signs
  out of Authentik too. An Authentik user with no console account gets the normal
  login page with a note, and password login still works. Without the secret set,
  nothing changes.

## [1.23.0] - 2026-11-07

### ✨ Added
- **Shift-click to select a range of slicers** on the Dashboard and Slicer Updates.
  Every slicer between the last box you clicked and this one takes the same state.
  A range stays inside one account and skips rows hidden by the filter.

## [1.22.0] - 2026-11-06

### ✨ Added
- **Pause and Resume for Uplynk accounts.** A paused account isn't synced or polled,
  and its slicers leave the Dashboard, Slicer Updates, Admin Slicers, the user
  assignment form and the new slicer account list. Direct requests for them are
  refused. Slicers keep running in Uplynk, and Resume brings back everything,
  including stars and user assignments. Both actions are in the audit log.
  Paused slicers stay in the Audit Log filter so past activity can still be found.

### 🗄️ Database
- Adds `uplynk_accounts.is_paused`. Existing accounts start unpaused.

## [1.21.7] - 2026-11-06

### ♻️ Changed
- **The floating bar for selected slicers now stands out from the cards behind it.**
  It has a deep cyan background, a bright cyan border and a soft glow, on both the
  Dashboard and Slicer Updates. Clear selection uses a lighter pink so it stays
  readable on the new background.

## [1.21.6] - 2026-11-06

### 🐛 Fixed
- **"Start a new update" is now a real button on the results page.** It was easy to
  miss as a bold caption. It's the primary button when everything updated, and an
  outlined one when Retry is offered, so Retry stays the main action.
- **Primary buttons that are links keep their text on hover.** The text turned the
  same pink as the hover background and disappeared. This also fixes Add Account,
  Add Slicer and Add User.

## [1.21.5] - 2026-11-06

### ♻️ Changed
- **`description` is now an ordinary setting in batch edits.** It no longer needs
  special handling: when it differs between the selected slicers it's a locked
  row like any other, and each slicer keeps its own unless you tick Override. When
  they all share one, it shows in the box.

## [1.21.4] - 2026-11-06

### 🐛 Fixed
- **A batch's configuration box no longer shows one slicer's values as if they
  applied to all.** It showed the first slicer's text, including settings that
  differ such as `libraries`. It now shows only settings with one value across
  the selected slicers.

### ✨ Added
- **Locked rows for settings that differ.** In a batch, these appear greyed out
  with each slicer's current value, and each slicer keeps its own. Tick Override
  to unlock one and set a single value on the slicers that have it. The change
  shows in Review like any other.
  Typing a locked setting into the box is refused, so it can't get around
  Override.

## [1.21.3] - 2026-11-06

### 🐛 Fixed
- **Batch configuration updates no longer overwrite settings you didn't edit.**
  A batch sent one configuration to every slicer and only protected the
  `description` line, so per-slicer settings such as `libraries` were replaced
  with the first slicer's. A batch now applies only your edits, and each slicer
  keeps everything else: a changed or removed line applies where the slicer has
  it, so an edit can't switch a setting on by accident, and a line added as new
  goes to every slicer. Editing a single slicer still sends the full text.

## [1.21.2] - 2026-11-06

### 🐛 Fixed
- **The dev setup runs database migrations on startup.** `docker-compose.dev.yml`
  skips `entrypoint.sh`, so a local database could fall behind and pages failed
  with `no such column`. Production was never affected.

## [1.21.1] - 2026-11-06

### ✨ Added
- **Sync and Sync all on the Dashboard**, with the same progress panel, for
  admins only. Regular users don't see them, since syncing is admin-only.

## [1.21.0] - 2026-11-06

### ✨ Added
- **Sync progress bars** on every Sync button, on both Slicer Updates and
  Uplynk Accounts. A panel shows an overall bar across accounts, plus a row for
  each account that animates while it runs and ends with its result or error.
  One account's sync is a single Uplynk call with no progress of its own, so
  only the overall bar has a real percentage.

### ♻️ Changed
- Sync all now syncs accounts one request at a time from the browser, so it
  isn't limited by the 30-second request timeout. Without JavaScript, the Sync
  buttons still work as before.

## [1.20.2] - 2026-11-06

### 🐛 Fixed
- **Slicer Updates shows every slicer's version and encoding profile.** The
  Select list used stored copies, which only exist for slicers captured while
  running, so slicers that hadn't run showed `—`, and states could be out of
  date. It now reads live values from Uplynk with one list call per account,
  and falls back to the stored copy with a warning if an account can't be read.
- The Select list shows full encoding profile IDs, so they can be read and copied.

### ✨ Added
- **Sync and Sync all** on Slicer Updates, to pick up slicers added or removed
  in Uplynk without leaving the page. Ticked slicers stay ticked. Sync all names
  any accounts it runs out of time for, so they can be synced individually, and
  asks for confirmation first because it can mark slicers inactive everywhere.

## [1.20.1] - 2026-11-06

### 🐛 Fixed
- **Slicer Updates is organized like the Dashboard.** It was one flat table,
  which didn't work with many slicers. Select now has workspace chips,
  collapsible sections with counts, Collapse all / Expand all, Select all per
  workspace, starred slicers first and the same filter. Once anything is
  selected, a floating bar shows the count and the Edit button, so long lists
  don't mean scrolling back for it. Review and Results are grouped by workspace
  too, and always start expanded so a remembered collapse can't hide a change.

### ♻️ Changed
- The Dashboard's section and chip code moved to
  `static/js/workspace_sections.js`, so both pages share it.

## [1.20.0] - 2026-11-06

### ✨ Added
- **Slicer Updates** (#71): a new admin-only tab for changing `slicer_version`,
  `configuration`, `encoding_profile_id` and, optionally, `plugin` on one
  slicer or a batch, in four steps: select, edit, review, results.
  - Every step reads the slicer's current settings from Uplynk first, and each
    slicer gets one PATCH holding only what changed. A slicer that already has
    the settings is skipped, so it doesn't restart.
  - Review shows old → new values and a configuration diff for each slicer.
    Running slicers are named and need confirming, because an update restarts
    them.
  - In a batch, one configuration goes to every slicer and each keeps its own
    `description` line. The text is sent whole because Uplynk replaces the
    configuration rather than merging it, and an empty one is refused.
  - Results explain each HTTP status: what it means, what to do next and
    Uplynk's own message, with a retry for anything that wasn't updated. One
    slicer failing doesn't stop the others.
  - Accounts whose saved key doesn't list a write scope get a warning, and
    their slicers can't be selected.
  - Each attempt goes in the audit log as `update_settings` with old and new
    values, and the config panel shows the new settings straight away, labelled
    "Updated from the console". The player settings API's `source` field can
    now also be `update`.
## [1.19.2] - 2026-11-04

### 📚 Docs
- The player test harness's repository is now `player-test-harness`; the
  README, `.env.example` and a config comment use the new name. No setting
  changes: `PLAYER_BASE_URL` and `PLAYER_API_URL` stay as they are.

## [1.19.1] - 2026-10-31

### 🐛 Fixed
- **Long slicer names no longer run under the state badge** on phones.
  Slicer ids have no spaces, so a long one couldn't wrap and overflowed
  its column; the name now breaks where it has to.

## [1.19.0] - 2026-10-21

### ✨ Added
- **Starred slicers**: ☆ on each card stars a slicer for you (stars are per
  user, so they don't reorder anyone else's dashboard). Starred slicers come
  first in their workspace with a gold border and ★, and a gold double rule
  separates them from the rest, the same look as the player test harness's
  pinned channels. New `slicer_stars` table (migration `f7a2c9d41b86`).
- **Filter box** on the dashboard: as you type, it hides slicers whose id,
  description, region or protocol don't match (`starred` matches starred
  ones). Workspace sections, counts and chips follow; hidden slicers are
  deselected so batch actions only reach what you can see, and Select all
  only selects visible cards. `/?q=` pre-fills it.

---

## [1.18.0] - 2026-10-19

### ✨ Added
- **Channel health badges** from the player test harness (v3.20.0) on each
  slicer card, next to **▶ Player**: green with the live edge's age, amber
  when behind, red when the channel is stale or erroring, grey without
  program dates. A slicer feeding several channels shows the worst; hover
  for the channel and details, click for its health history in the player.
  Fetched server to server from the player's `/api/health/slicers` with
  the same `PLAYER_API_TOKEN`, cached a minute, and refreshed by the
  account polling. `PLAYER_API_URL` is where this container reaches the
  player (default `PLAYER_BASE_URL`). If the player is unreachable the
  badges are simply absent.

---

## [1.17.0] - 2026-10-19

### ✨ Added
- **Slicer settings API** for the player test harness:
  `GET /api/slicers/<slicer>/settings` with `Authorization: Bearer
  <PLAYER_API_TOKEN>`. Answers from the stored config (never calls
  Uplynk) with allowlisted keys only — today `wallclock`, as
  `true`/`false`, or `null` when no config has been captured — plus the
  capture time. The passphrase and URLs never leave the console. Off
  (404) unless `PLAYER_API_TOKEN` is set; the player shows it next to
  its ID3 latency, since only `wallclock: 1` slicers write the encoder
  time into ID3.

---

## [1.16.1] - 2026-10-18

### 🐛 Fixed
- `PLAYER_BASE_URL` set in `.env` never reached the app:
  `docker-compose.yml` passes only the variables it lists. It's passed
  now, so the **▶ Player** links from v1.16.0 appear once it's set.

---

## [1.16.0] - 2026-10-18

### ✨ Added
- **▶ Player** link on each slicer card, to the player test harness's
  channel for that slicer (`<PLAYER_BASE_URL>/channels/by-slicer/<slicer>`;
  one channel opens the player, several open its dashboard filtered to
  them). Shown only when `PLAYER_BASE_URL` is set.
- `/slicers/by-id/<slicer>`: jumps to a slicer's card by its Uplynk id
  (the player harness links here). Opens the card's account section for
  that visit if it was collapsed and highlights the card. Unknown or
  unassigned slicers go back to the dashboard with a note.

---

## [1.15.3] - 2026-10-17

### 🐛 Fixed
- With more than one gunicorn worker on a fresh database, every worker ran
  the admin bootstrap and the losers crashed on the `users.email` unique
  constraint (gunicorn respawned them). The loser now rolls back quietly.
- `Control server error: Permission denied: '/app/.gunicorn'` at startup:
  gunicorn 26's control socket is now disabled (it isn't used).
- The deploy's `docker image prune --filter label=app=csl-slicer-console`
  never matched anything because the label was only on the container. The
  image now carries it.

---

## [1.15.2] - 2026-10-16

### 💄 Changed
- The header title ("CSL Slicer Console") now uses **Space Grotesk** at
  20px instead of Helvetica at 16px. The brand tile and version pill grow
  to match.
- Page titles (e.g. "Slicers") shrink from 36px to 26px.
  Closes [#61](https://github.com/jj358mhz/csl-slicer-console/issues/61).

---

## [1.15.1] - 2026-10-16

### 🐛 Fixed
- The config panel header now says where the capture came from. After
  **↻ Refresh** it reads `Refreshed · <time>` instead of
  `Captured at start · <time>`. Once the slicer stops, it reads
  `From last run · refreshed <time>`, or `Not running · refreshed <time>`
  if Refresh ran while it was stopped. Automatic captures keep their
  labels, and the next start goes back to `Captured at start`.
  Closes [#59](https://github.com/jj358mhz/csl-slicer-console/issues/59).

---

## [1.15.0] - 2026-10-16

### ✨ Added
- **Refresh button in the config panel.** Pulls the slicer's configuration
  from Uplynk on demand and stores it as the current capture, whether or
  not the slicer is running. If the fetch fails, the previous capture stays
  and the error is shown.

### 🐛 Fixed
- A running slicer that **re-initializes** (Slicing → Initializing, e.g.
  after a plugin version change) now has its config re-captured. Before,
  Initializing counted as "still running", so the panel kept showing the
  old plugin version.
  Closes [#57](https://github.com/jj358mhz/csl-slicer-console/issues/57).

---

## [1.14.0] - 2026-10-16

### ✨ Added
- **Plain-language hint for "Unknown end point" errors.** When a slicer
  control action (e.g. Content Start, Blackout) gets HTTP 404
  `Unknown end point`, the result panel now explains it above the raw
  response: the slicer didn't recognise the command, most often because it
  isn't capturing yet (check the source; Status shows `state: -1` and no
  incoming bytes), but possibly a slicer version or configuration issue.
  The raw response stays visible and the audit log is unchanged.
  Closes [#55](https://github.com/jj358mhz/csl-slicer-console/issues/55).

---

## [1.13.1] - 2026-10-16

### 🐛 Fixed
- The config panel header now **always** shows the capture date with the
  time (`From last run · captured Oct 16, 17:18:48`). v1.13.0 left it off
  for captures from today, which read as ambiguous.
  Closes [#53](https://github.com/jj358mhz/csl-slicer-console/issues/53).

---

## [1.13.0] - 2026-10-16

### ✨ Added
- **Copy buttons for each config panel section.** The panel is now split
  into **Summary**, **Connection** and **Configuration**, each with a copy
  button: Summary and Connection copy `Label: value` lines, Configuration
  copies the `configuration` string exactly as Uplynk returned it. The
  per-field copy buttons on the URLs and passphrase stay.

### 🐛 Fixed
- **Config panel capture time now includes the date when it isn't today**
  (e.g. `From last run · captured Oct 14, 17:06:28`), since a last-run config
  can be days old. Today's captures still show just the time.
- Removed the extra `·` in the "From last run" header
  (`captured · 17:06:28` → `captured 17:06:28`).
  Closes [#51](https://github.com/jj358mhz/csl-slicer-console/issues/51).

---

## [1.12.0] - 2026-10-16

### ✨ Added
- **Slicer config panel.** A **Config** toggle on each slicer card shows or
  hides the slicer's configuration from the v4 retrieve endpoint: protocol
  (and RIST profile), region, slicer version, encoding profile, plugin
  (`<id> · v<version>`, or `none`), source IP, target state, description,
  created time, the streaming URL, slicer API URL and passphrase (each with
  a copy button), and the line-delimited `configuration` string as a
  `key: value` table. Open panels are remembered across reloads.
  Closes [#49](https://github.com/jj358mhz/csl-slicer-console/issues/49).
- The config is **captured once per run**: when a poll first sees the slicer
  running (including starts made outside the console), after a console
  Start, or the first time a running slicer has nothing stored. It's stored
  server-side (encrypted, since it carries the passphrase), shared by every
  user, and never re-queried while the slicer runs. Opening the panel reads
  only the database.
- After a stop the last config stays visible, marked **From last run**,
  until the next start replaces it. A failed capture is shown in the panel
  alongside the previous capture and retried on the next poll.

### ♻️ Changed
- New migration adds `config_encrypted`, `config_captured_at`,
  `config_capture_pending` and `config_error` to `slicers`.

---

## [1.11.0] - 2026-10-10

### ✨ Added
- **Blackout** and **Content Start** now get the same 1s follow-up as
  Start/Stop: after a successful console action, the slicer is polled every
  second until the badge reads Blackout / Slicing (capped at 30s), and the
  result panel shows the state timeline with dwell times. Previously the
  badge kept its old state until the next 30s poll.
  Closes [#47](https://github.com/jj358mhz/csl-slicer-console/issues/47).

### ♻️ Changed
- If a followed action never reaches its expected state before the cap,
  the timeline's live counter freezes instead of counting up forever.

---

## [1.10.0] - 2026-10-10

### ✨ Added
- **State timeline in the Start/Stop result panel.** After a successful
  Start or Stop, the result panel lists each state the slicer passes
  through, the local time it was first seen, and how long it stayed
  (e.g. `Slicing 2s → Stopping 4s → Stopped`). The current state's time
  counts up live. Built client-side from the 1s badge refresh, so accurate
  to about a second; nothing is stored.
  Closes [#45](https://github.com/jj358mhz/csl-slicer-console/issues/45).

### ♻️ Changed
- **Stopping** now gets the same 1s badge refresh as Initializing, so
  Stopping → Stopped shows promptly even when the stop came from outside the
  console. The Stop watch hands off to it, as Start does at Initializing,
  so a slicer never gets more than one request per second.

---

## [1.9.3] - 2026-10-10

### ♻️ Changed
- **Stopping** state badge now pulses, alongside Initializing, Slicing and
  Blackout. It keeps the same grey fill as Stopped; only a soft white glow
  is added. Closes [#43](https://github.com/jj358mhz/csl-slicer-console/issues/43).

---

## [1.9.2] - 2026-10-10

### ♻️ Changed
- **Ready** state badge is now solid green (`#58b263`) with dark text,
  instead of the plain grey fallback. It does not pulse.
  Closes [#41](https://github.com/jj358mhz/csl-slicer-console/issues/41).

---

## [1.9.1] - 2026-10-10

### 🐛 Fixed
- After **Start** (or **Stop**), the badge stayed on its old state until the
  next 30s poll, so a fast startup could skip past **Initializing** without
  it ever showing (e.g. a `start_blackout` slicer going Stopped →
  Initializing → Blackout inside one poll window). A successful, non-dry-run
  Start/Stop, from a tile or the batch bar, now polls that slicer every
  second until it leaves Stopped (start) or reaches Stopped (stop), for up
  to 2 minutes. Once it's Initializing, the badge's own 1s poll takes over.
  Closes [#39](https://github.com/jj358mhz/csl-slicer-console/issues/39).

### ♻️ Changed
- **Blackout** badges now pulse too (purple glow), alongside Initializing and
  Slicing.

---

## [1.9.0] - 2026-10-10

### ✨ Added
- **Initializing** state badge is now mustard (`#d4aa3c`) with dark text,
  instead of the plain grey fallback.
- While a slicer is **Initializing**, its tile refreshes every second (via
  the single-slicer state route) until it moves to Slicing, Ready,
  Blackout, or any other state, then drops back to the 30s workspace poll.
  Closes [#33](https://github.com/jj358mhz/csl-slicer-console/issues/33).
- **Initializing** and **Slicing** badges pulse with a soft glow (1.6s
  cycle) so live and starting-up slicers stand out. The pulse is pinned
  to the page clock, so poll swaps don't restart it, and it is turned off
  under `prefers-reduced-motion`.

---

## [1.8.0] - 2026-10-10

### ✨ Added
- Confirmation dialog before **Start**, **Stop**, **Content Start**, and
  **Blackout** on the individual slicer tile buttons, which previously fired
  immediately. The dialog names the slicer and explains what the action does.
  Status and State still fire without a prompt, and dry-run mode skips the
  dialog. Closes [#31](https://github.com/jj358mhz/csl-slicer-console/issues/31).

### ♻️ Changed
- Batch-bar confirmation now covers **Start** too, and applies when a single
  slicer is selected (previously it only prompted for 2+ slicers).
- The confirmation dialog is keyboard-accessible: focus starts on Cancel,
  Tab stays inside the dialog, Esc or a backdrop click cancels, and focus
  returns to the button that opened it. The Confirm button is tinted to
  match the action (purple Blackout, red Stop, green Start / Content Start).

---

## [1.7.1] - 2026-10-06

### ♻️ Changed
- Blackout action button is now purple, matching the Blackout state badge
  (`#9547F3`), instead of sharing Stop's red treatment. Applies to both the
  per-tile button and the batch toolbar button.
  ([#30](https://github.com/jj358mhz/csl-slicer-console/pull/30))

### 📚 Docs
- README dashboard highlight corrected from four to six action buttons per
  card (Start/Stop were added in 1.4.0) and notes the color coding.

---

## [1.7.0] - 2026-09-23

### ✨ Added
- Live thumbnail previews on slicer tiles — a small preview image next to
  the slicer name, sourced from Uplynk's `thumb_url`, so you can glance at
  a tile and confirm a live slicer is actually receiving video. Refreshes
  in place via the existing 30s HTMX poll, same as the state badge. Served
  through a backend proxy (Uplynk returns the URL over plain `http://`,
  which an HTTPS-served console can't embed directly) with a short
  in-process cache to collapse duplicate fetches from concurrent viewers.
  Closes [#28](https://github.com/jj358mhz/csl-slicer-console/issues/28).

---

## [1.6.0] - 2026-09-17

### ✨ Added
- `docker-compose.local.yml` overlay and a new README "Running your own
  instance" section for self-hosting outside the author's homelab — plain
  bridge network and a published host port instead of the `auth-net`
  external network the production compose file assumes. (#25)

---

## [1.5.0] - 2026-09-13

### ♻️ Changed
- Coalesced dashboard state polling — one `list_slicers()` call per account per 30-second interval, instead of one `retrieve_slicer()` call per slicer. For a 9-slicer account that's a 9× reduction in Uplynk API traffic. Per-slicer polling on `GET /slicers/<id>/state` stays available for on-demand refresh. (#16)
- Skipped no-op DB writes on state polls. When `last_state` and `connection_mode` both match what's already on the row, the poll commits nothing (including `last_seen_at`). For a steady-state fleet that's zero SQLite writes across a polling interval rather than one per slicer. (#15)

---

## [1.4.0] - 2026-09-13

### ✨ Added
- Admin scope viewer on the Uplynk account edit form — displays the scopes granted to each stored scoped API key as badges with hover tooltips. Read-only, admin-only. (#14)

### 🐛 Fixed
- Corrected scoped API key scope string in file-upload help text and test fixture (`video.services.ingest.slicer.cloudslicer.live:read` — was missing `.slicer`).

### ♻️ Changed
- Reconciled the two Uplynk slicer state vocabularies in a canonical `app/uplynk/states.py` module. Retrieve vocab (`Slicing`, `AdBreak`, `Blackout`, `Stopped`, etc — 8 values) renders on tile badges via `slicer.last_state`; SHA1 control vocab (`Capture`, `Ad`, `Replace`, `Blackout` — 4 values) lands in `AuditEvent.response_snippet` only. Only `Blackout` spells identically in both. (#11)
- Start/Stop actions for slicers on the dashboard and batch bar. Uses the v4 PATCH endpoint with `target_state: Ready|Stopped`, JWT auth. Requires the `:write` scope on the account's scoped key; without it, the call 403s and the audit log captures why. (#1)

---

## [1.3.0] — 2026-09-12

### Added

- 🔄 **Auto-polling state badges** — slicer state badges refresh every 30s via HTMX polling on `GET /slicers/<id>/state`. No page reload, no new JS. Falls through to the last-known state on transient Uplynk errors rather than 500ing. Closes [#2](https://github.com/jj358mhz/csl-slicer-console/issues/2).
- 🛰️ **SRT push/pull qualifier** — tile meta line now reads `us-east-1 · SRT pull` (or `push`) instead of just `SRT`. Populated at sync time from the v4 API's `connection_mode` field. Closes [#3](https://github.com/jj358mhz/csl-slicer-console/issues/3).
- 🔌 New `retrieve_slicer()` on the v4 discovery client and `poll_slicer_state()` service (access-checked, same policy as `control_slicer`).
- 🗄️ New `connection_mode` column on `slicers` (Alembic migration `5ca8377f1cb7`).

---

## [1.2.1] — 2026-09-12

### Fixed

- 📱 **Mobile section collapse** — tapping section headers on iOS/mobile now toggles collapse as it does on desktop. v1.1.0 disabled this under 640px on the assumption phones needed a simpler view; that assumption was wrong. Fixes [#4](https://github.com/jj358mhz/csl-slicer-console/issues/4).
- 🧭 **Mobile workspace chip nav** — chip nav now renders on narrow viewports with horizontal scroll, instead of being hidden. Jump-to-workspace is most useful on the smallest screens. Section headers also get a 44px minimum tap target (Apple HIG). Fixes [#5](https://github.com/jj358mhz/csl-slicer-console/issues/5).

---

## [1.2.0] — 2026-09-11

### Added

- 📋 **Copy JSON button** — hovering a slicer result block reveals a copy icon in the top-right corner. Click to copy the raw JSON body to the clipboard; a green "Copied" flash confirms. Only shows when the response is structured JSON (skipped for plain-text and errors).

---

## [1.1.1] — 2026-09-11

### Fixed

- 🧭 Workspace chip nav now updates the active chip immediately on click, so short/collapsed dashboards give visual feedback even when there's no scroll to perform.
- 📏 Sections scroll to just under the sticky chip nav (via `scroll-margin-top`) instead of hiding behind it.
- 🚢 Deploy workflow now pulls tags before running `git describe`, so the version badge reflects the tagged release instead of falling back to the short SHA.
- 🐳 Dockerfile `ARG APP_VERSION` moved to the end of the runtime stage so cache invalidates only on that final layer when the version changes, instead of silently reusing a cached `dev` value.

---

## [1.1.0] — 2026-09-11

### Added

**Dashboard navigation**
- 📁 **Collapsible workspace sections** — click a section header to collapse or expand its slicer grid. Chevron rotates, cards slide with a 200ms max-height transition. Collapsed state persists in `localStorage` per workspace username.
- 🔢 **Slicer counts** — each section header shows the number of slicers in that workspace, e.g. `EVERPASS (12)`.
- 🧭 **Workspace chip nav** — sticky chip row under the page header for jumping between workspaces. Click a chip to smooth-scroll to that section; the active chip highlights automatically as you scroll (IntersectionObserver-driven). Hides on narrow viewports.
- ⏬ **Collapse all / Expand all** — buttons in the page header alongside the Dry-run toggle. Bulk-toggle every section at once, state syncs to storage.
- ✅ **Batch-safe collapse** — batch bar count still reflects checked slicers inside collapsed sections. Section-level "Select all" works without expanding the section.
- 📱 **Narrow-viewport safety** — under 640px, chip nav hides and sections force open so the dashboard stays usable on mobile.

**Version transparency**
- 🏷️ **Live version badge** — magenta pill in the top nav shows the deployed version (from `git describe --tags --always --dirty`), links to the GitHub releases page. Reads from the `APP_VERSION` env var baked in at Docker build time by the deploy workflow; falls back to `dev` locally.

### Changed

- 🎨 CSS reorganized: new section `19. Dashboard nav & collapsible sections` and `20. Version badge` appended at the end of `app.css`.
- 🚢 Deploy workflow now injects the git-described version as a Docker build arg on every push.

---

## [1.0.1] — 2026-09-12

### Added

- 🎨 Favicon set (multi-size `.ico` + PNG + `apple-touch-icon` + web manifest) matching the magenta gradient brand mark.
- 📝 Every page title now reads `CSL Slicer Console — <page>` so the site name stays visible in the browser tab strip.

---

## [1.0.0] — 2026-09-11

Initial public release. Replaces the single-user Python CLI with a
multi-tenant Flask + HTMX web app.

### Added

**Auth & multi-tenancy**
- 🔐 Email + argon2 password auth with Flask-Login sessions and CSRF protection.
- 👥 Admin vs regular user roles. Admins see every active slicer; regular users see only their assigned slicers.
- 🧑 Full user CRUD with self-protection (can't demote or delete yourself).
- 🎯 Per-user slicer assignment via checkbox UI (grouped by Uplynk account).

**Uplynk integration**
- 🏢 Register multiple Uplynk workspaces with two credential types, stored **Fernet-encrypted** at rest:
  - **Legacy API key** — CSL slicer control (SHA1-signed body).
  - **Scoped API Key** *(optional)* — upload the `.env` file from Uplynk's Scoped API Keys page.
- 🔑 Scoped keys authenticate via ES256-signed JWTs sent in `X-Auth-Uplynk-Jwt`, matching Uplynk's XAuth spec.
- 🔍 One-click **Sync** populates slicers from `/api/v4/ingest/cloud-slicers/live/slicers` — no more hand-maintained URL lists.
- ✏️ Manual slicer entry as a fallback when a scoped key isn't available. Manual slicers survive sync cycles.

**Dashboard & control**
- 🎛️ HTMX dashboard grouped by workspace with live state pills (Slicing / AdBreak / Blackout / Stopped).
- 🕹️ Four action buttons per slicer — `status`, `state`, `content_start`, `blackout` — inline JSON results, no page reload.
- ✅ Batch operations: per-card checkboxes, section select-all, floating action bar, parallel fire, confirmation modal for destructive multi-slicer actions.
- 🧪 Dry-run toggle skips the real API call but still writes an audit event.

**Audit trails**
- 📜 **Slicer Control log** — every attempt with actor, HTTP status, response snippet, and dry-run flag. Per-user history view + admin filter by user / slicer / method.
- 🕵️ **Admin Activity log** — user CRUD, account CRUD, slicer CRUD, and sync events. Filter by actor and category.

**UI polish**
- 🎨 Uplynk-inspired dark theme (near-black surfaces, magenta `#ec1e79` accent, semantic state colors). Design language shared with `scte-plugin-generator`.
- 🏷️ Gradient "C" brand mark in the top nav.

**Ops & tooling**
- 🐳 Multi-stage Dockerfile using [uv](https://docs.astral.sh/uv/) for fast, reproducible builds; runs as non-root.
- 🧩 Portainer-managed Git-backed stack on `auth-net`, fronted by Caddy at `csl.telcomjj.com`.
- ⚙️ GitHub Actions: lint + tests on PRs; SSH deploy to the Utility Pi on push to `main`.
- 🧪 95 tests covering crypto, discovery client, sync service, CRUD flows, auth, HTMX routes, and audit views.
- 📚 README documents architecture, data model, dev workflow, and deployment.