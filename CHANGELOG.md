# Changelog

## 2026-12-24 — 0.7.0

- New look: a dark early-90s desktop. Services are icons in one window, a Status
  window sums up the jobs, and each project's jobs have a window of their own.
- Click a project's title bar to collapse it. The browser remembers which are
  closed. Phones start with projects closed. A project with a failed job always opens.
- New `icon` field for `[[link]]`. Without it, pi-links picks an icon from the name
  or group.
- All services share one window. A link's `group` now sets its place in it.
- Descriptions show when you point at a service or job.
- A pass from today shows its time, an older one its date. Point at it for both.
- The page now has one small script, allowed by its hash, and two pixel fonts served
  by pi-links. Their licence is in `pi_links/fonts/LICENSE.txt`.

## 2026-12-24 — 0.6.0

- Every systemd timer on the page shows its last result, when it finished and
  why it failed. No setup needed.
- New `pi-links-run` command records the result of a cron job. Put it in front of
  the command in the crontab.
- The page now runs as a `pi-links` system user, which the installer creates. It
  used a temporary user, which D-Bus can refuse.
- The page service now has a state folder, `/var/lib/pi-links-page`, and may use
  Unix sockets to ask systemd for results. Run the installer to upgrade.

## 2026-11-19 — 0.5.1

- The scan now counts a port that redirects to another site as a web service,
  for apps such as Stremio whose server sends the browser to a hosted web app.

## 2026-11-19 — 0.5.0

- Added a scan that finds web services, systemd timers and cron jobs on its own,
  run by `pi-links-scan.timer` (weekly by default) and once at install.
- `links.toml` now changes what the scan finds: match links by `port` and tasks
  by `match`, hide either with `hide = true`, or add items the scan cannot see.
  A port link no longer needs `name`.
- New settings: `PI_LINKS_DISCOVERY_FILE`, `PI_LINKS_SCAN_SCHEDULE`. The
  installer asks for the scan schedule.
- New command: `python3 -m pi_links scan`.
- The footer shows when the last scan ran.
- Smaller text across the page.

## 2026-11-19 — 0.4.0

- Added `status_file` and `status_max_age_hours` to `[[task]]`. A task shows when
  it last passed, or that it failed, is overdue or has no result yet.

## 2026-11-19 — 0.3.1

- Smaller text and spacing in the Scheduled tasks section.

## 2026-11-19 — 0.3.0

- Added a `group` field to `[[task]]`. Scheduled tasks are shown under a heading
  for each project.

## 2026-11-19 — 0.2.0

- Added `[[task]]` entries and a "Scheduled tasks" section for jobs with no web page.

## 2026-11-19 — 0.1.0

- First release: links page, TOML link list with live reload, `check-config`,
  installer, uninstaller and systemd service.
