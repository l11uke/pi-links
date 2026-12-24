"""Builds the page. Styled as a dark early-90s desktop: services are icons in one
window, and each project's scheduled tasks are a window that collapses."""

from __future__ import annotations

import base64
import hashlib
from datetime import datetime
from html import escape
from urllib.parse import urlsplit

from . import __version__
from .config import Link, Task
from .icons import icon_name, icon_svg
from .status import Status, format_time, format_when, read_status

STYLE = """
@font-face { font-family: "Pi Links Pixel"; font-weight: 400; src: url("/pixel-14.woff2?v=@V@") format("woff2"); }
@font-face { font-family: "Pi Links Pixel"; font-weight: 700; src: url("/pixel-14-bold.woff2?v=@V@") format("woff2"); }
:root {
  --desktop: #1e1e1e; --face: #4a4a4a; --light: #8a8a8a; --dark: #262626; --well: #161616;
  --ground: #0b0b0b; --text: #f2f2f2; --muted: #bdbdbd; --active: #1c1c80; --idle: #666;
  --alert: #9a4218; --pass: #8fd6a4; --attention: #ffa477;
}
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; text-size-adjust: 100%; }
body {
  background: conic-gradient(#282828 25%, var(--desktop) 0 50%, #282828 0 75%, var(--desktop) 0) 0 0 / 4px 4px;
  color: var(--text); font: 14px/19px "Pi Links Pixel", "MS Sans Serif", Arial, sans-serif; font-kerning: none;
  margin: 0; min-height: 100vh; padding: 20px clamp(8px, 2vw, 28px); -webkit-font-smoothing: none;
}
h1, h2, p, ul { font: inherit; margin: 0; padding: 0; }
h1, h2, strong, th { font-weight: 700; }
.window { background: var(--face); border: 1px solid #000; box-shadow: inset 1px 1px 0 var(--light), inset -1px -1px 0 var(--dark); min-width: 0; padding: 4px; }
.shell { margin: 0 auto; max-width: 1200px; }
.bar { background: var(--active); border: 1px solid #000; display: flex; min-height: 24px; }
.bar h1, .bar h2 { align-self: center; flex: 1; min-width: 0; overflow-wrap: anywhere; padding: 2px 32px 2px 8px; text-align: center; }
.button { align-items: center; background: #6b6b6b; border-right: 1px solid #000; box-shadow: inset 1px 1px 0 #a6a6a6, inset -1px -1px 0 #353535; display: flex; flex: none; justify-content: center; width: 24px; }
.body { background: var(--ground); border: 1px solid #000; border-top: 0; padding: 5px 10px; }
.mdi { align-items: flex-start; background: var(--well); border: 1px solid #000; border-top: 0; display: flex; flex-wrap: wrap; gap: 16px; padding: 16px; }
.mdi > * { min-width: 0; }
.services { flex: 999 1 560px; }
.icons { display: grid; gap: 8px 0; grid-template-columns: repeat(auto-fill, minmax(112px, 1fr)); list-style: none; padding: 14px 8px; }
.icons a { align-items: center; color: var(--text); display: flex; flex-direction: column; gap: 6px; overflow-wrap: anywhere; padding: 8px 4px; text-align: center; text-decoration: none; }
.icons a:hover { background: var(--active); }
.status { flex: 1 1 320px; }
.status .body { display: flex; gap: 16px; padding: 20px 18px; }
.status .body p { min-width: 0; overflow-wrap: anywhere; }
.status svg { flex: none; }
.notice { flex: 1 1 100%; }
.notice .bar { background: var(--alert); }
.notice .body { overflow-wrap: anywhere; padding: 12px 18px; }
.notice ul { padding-left: 20px; }
.empty { padding: 12px 18px; }
code { font: inherit; font-weight: 700; overflow-wrap: anywhere; }
.projects { display: flex; flex: 1 1 100%; gap: 16px; }
.column { display: flex; flex: 1 1 0; flex-direction: column; gap: 16px; min-width: 0; }
.project .bar { background: var(--idle); cursor: pointer; list-style: none; }
.project .bar::-webkit-details-marker { display: none; }
.project .bar h2 { padding: 2px 8px; }
.project.failed .bar { background: var(--alert); }
.button.toggle { border-left: 1px solid #000; border-right: 0; }
.project:not([open]) .up, .project[open] .down { display: none; }
table { border-spacing: 0; width: 100%; }
th, td { overflow-wrap: anywhere; padding: 5px 8px 5px 0; text-align: left; vertical-align: top; width: 33%; }
td { color: var(--muted); }
th { width: 34%; }
.passed { color: var(--pass); }
.attention { color: var(--attention); }
footer { display: flex; flex-wrap: wrap; gap: 5px; padding-top: 5px; }
footer span { box-shadow: inset 1px 1px 0 var(--dark), inset -1px -1px 0 var(--light); padding: 4px 12px; }
footer span:first-child { flex: 1 1 260px; padding: 4px 8px; }
a:focus-visible, summary:focus-visible { outline: 2px dotted #f3c969; outline-offset: -4px; }
@media (max-width: 760px) {
  .projects { flex-direction: column; }
  .column { display: contents; }
}
@media (max-width: 600px) {
  body { padding: 6px; }
  .mdi, .projects { gap: 8px; }
  .mdi { padding: 8px; }
  .status { order: -1; }
  .notice { order: -2; }
  .status .body { padding: 14px; }
  .icons { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .project .bar { min-height: 44px; }
  .project .button { width: 36px; }
  tr { column-gap: 10px; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); grid-template-rows: auto 1fr; padding: 7px 0; }
  tr + tr { border-top: 1px solid #333; }
  th, td { padding: 0; width: auto; }
  td.result { grid-column: 2; grid-row: 1 / 3; text-align: right; }
}
""".replace("@V@", __version__)

# Runs once the windows exist. Without it, every window is open.
SCRIPT = """
(function () {
  var phone = window.matchMedia("(max-width: 600px)").matches;
  document.querySelectorAll("details.project").forEach(function (box) {
    var key = "pi-links:" + box.dataset.project, failed = box.classList.contains("failed"), saved = null;
    try { saved = localStorage.getItem(key); } catch (e) {}
    box.open = failed || (saved ? saved === "open" : !phone);
    box.querySelector("summary").addEventListener("click", function () {
      if (failed) return;
      try { localStorage.setItem(key, box.open ? "closed" : "open"); } catch (e) {}
    });
  });
})();
"""
SCRIPT_HASH = "sha256-" + base64.b64encode(hashlib.sha256(SCRIPT.encode()).digest()).decode()

_MENU = (
    '<span class="button" aria-hidden="true"><svg width="12" height="4" viewBox="0 0 12 4" shape-rendering="crispEdges">'
    '<path d="M1 1h11v3H1z"/><path fill="#fff" d="M0 0h11v3H0z"/></svg></span>'
)
_TOGGLE = (
    '<span class="button toggle" aria-hidden="true">'
    '<svg class="up" width="11" height="6" viewBox="0 0 11 6" shape-rendering="crispEdges"><path fill="#fff" d="M1 1h9v1H1zM2 2h7v1H2zM3 3h5v1H3zM4 4h3v1H4zM5 5h1v1H5z"/></svg>'
    '<svg class="down" width="11" height="6" viewBox="0 0 11 6" shape-rendering="crispEdges"><path fill="#fff" d="M5 0h1v1H5zM4 1h3v1H4zM3 2h5v1H3zM2 3h7v1H2zM1 4h9v1H1z"/></svg></span>'
)
_BADGE = "M7 1h8v1h3v2h2v3h1v8h-1v3h-2v2h-3v1H7v-1H4v-2H2v-3H1V7h1V4h2V2h3z"
_TICK = "M15 6h2v2h-1v2h-1v1h-1v2h-1v1h-1v2h-2v-1H9v-1H8v-1H7v-1H6v-2h2v1h1v1h1v1h1v-2h1v-1h1V9h1V7h1z"
_BANG = "M9 4h4v9H9zM9 15h4v3H9z"


def _url_host(host: str, port: int, scheme: str) -> str:
    default = (scheme == "http" and port == 80) or (scheme == "https" and port == 443)
    return host if default else f"{host}:{port}"


def link_href(link: Link, host: str) -> str:
    if link.url:
        return link.url
    return f"{link.scheme}://{_url_host(host, link.port, link.scheme)}{link.path}"


def link_target(link: Link) -> str:
    if link.url:
        hostname = urlsplit(link.url).hostname or ""
        return hostname.removeprefix("www.")
    return f"port {link.port}"


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}{'' if number == 1 else 's'}"


def _bar(title: str, level: str = "h2") -> str:
    return f'<div class="bar">{_MENU}<{level}>{escape(title)}</{level}></div>'


def _render_link(link: Link, host: str) -> str:
    tip = f"{link.description} ({link_target(link)})" if link.description else link_target(link)
    return (
        f'<li><a href="{escape(link_href(link, host), quote=True)}" title="{escape(tip, quote=True)}">'
        f"{icon_svg(icon_name(link))}{escape(link.name)}</a></li>"
    )


def _describe(task: Task, status: Status | None) -> tuple[str, str]:
    """Return the kind (passed, attention, waiting or blank) and text of a result."""
    if status is None:
        return "", ""
    when = status.checked_at
    detail = f": {status.summary}" if status.summary else ""
    if status.state == "passed":
        return "passed", f"Passed {format_when(when)}{detail}"
    if status.state == "failed":
        return "attention", f"Failed {format_time(when)}{detail}"
    if status.state == "overdue":
        return "attention", f"Overdue, last passed {format_time(when)}"
    if status.state == "never":
        return "attention", "No result yet"
    if status.state == "none":
        return "waiting", "No result yet"
    if status.state == "running":
        return "running", f"Running since {format_time(when)}" if when else "Running now"
    if status.state == "stopped":
        return "attention", f"Timer stopped, last ran {format_time(when)}" if when else "Timer stopped"
    if not task.status_file and (task.match or "").endswith(".timer"):
        return "attention", "Cannot read the result from systemd"
    return "attention", "Result file unreadable"


def _task_status(task: Task, results: dict[str, Status]) -> Status | None:
    if task.status_file:
        return read_status(task.status_file, task.status_max_age_hours)
    return results.get(task.match) if task.match else None


def _render_task(task: Task, status: Status | None) -> tuple[str, str]:
    kind, text = _describe(task, status)
    exact = f' title="{escape(format_time(status.checked_at), quote=True)}"' if status and status.checked_at else ""
    about = f' title="{escape(task.description, quote=True)}"' if task.description else ""
    color = f" {kind}" if kind in ("passed", "attention") else ""
    row = (
        f'<tr><th scope="row"{about}>{escape(task.name)}</th><td>{escape(task.schedule)}</td>'
        f'<td class="result{color}"{exact}>{escape(text)}</td></tr>'
    )
    return kind, row


def _render_status(kinds: list[tuple[str, str, Status | None]]) -> str:
    problems = [(name, status) for name, kind, status in kinds if kind == "attention"]
    counts = {kind: sum(1 for _, found, _ in kinds if found == kind) for kind in ("passed", "waiting", "running")}
    if not problems:
        headline = "Nothing has failed."
    elif len(problems) > 1:
        headline = f"{len(problems)} jobs need attention."
    else:
        name, status = problems[0]
        headline = {"failed": f"{name} failed.", "overdue": f"{name} is overdue."}.get(
            status.state, f"{name} needs attention.")
    lines = []
    if counts["passed"]:
        lines.append(f"{_count(counts['passed'], 'job')} passed {'its' if counts['passed'] == 1 else 'their'} last run.")
    if counts["running"]:
        lines.append(f"{counts['running']} running now.")
    if counts["waiting"]:
        one = counts["waiting"] == 1
        lines.append(f"{counts['waiting']} {'is' if one else 'are'} waiting for {'its' if one else 'their'} first.")
    fill, mark = ("#e0703c", _BANG) if problems else ("#4d9a62", _TICK)
    return (
        f'<section class="window status">{_bar("Status")}<div class="body">'
        f'<svg aria-hidden="true" width="44" height="44" viewBox="0 0 22 22" shape-rendering="crispEdges">'
        f'<path fill="{fill}" d="{_BADGE}"/><path fill="#fff" d="{mark}"/></svg>'
        f'<p><strong{" class=attention" if problems else ""}>{escape(headline)}</strong>'
        + "".join(f"<br>{escape(line)}" for line in lines)
        + "</p></div></section>"
    )


def _group_order(name: str) -> tuple[bool, str]:
    """Alphabetical, with the catch-all groups last."""
    return (name in ("Services", "Other"), name.lower())


def _render_projects(tasks, results: dict[str, Status]) -> tuple[str, list]:
    groups: dict[str, list[Task]] = {}
    for task in tasks:
        groups.setdefault(task.group, []).append(task)
    kinds: list[tuple[str, str, Status | None]] = []
    columns: list[list[str]] = [[], []]
    # Biggest first, each to the shorter column, so both end at a similar height.
    heights, place = [0, 0], {}
    for name in sorted(groups, key=lambda name: (-len(groups[name]), _group_order(name))):
        place[name] = heights.index(min(heights))
        heights[place[name]] += len(groups[name]) + 2
    for order, name in enumerate(sorted(groups, key=_group_order)):
        rows, failed = [], False
        for task in groups[name]:
            status = _task_status(task, results)
            kind, row = _render_task(task, status)
            kinds.append((task.name, kind, status))
            failed = failed or kind == "attention"
            rows.append(row)
        # Phones show one column, where `order` restores alphabetical order.
        columns[place[name]].append(
            f'<details open class="window project{" failed" if failed else ""}" style="order:{order}" '
            f'data-project="{escape(name, quote=True)}"><summary class="bar">{_MENU}<h2>{escape(name)}</h2>{_TOGGLE}</summary>'
            f'<div class="body"><table><tbody>{"".join(rows)}</tbody></table></div></details>'
        )
    html = "".join(f'<div class="column">{"".join(column)}</div>' for column in columns if column)
    return f'<div class="projects">{html}</div>', kinds


def _notice(title: str, body: str) -> str:
    return f'<section class="window notice" role="alert">{_bar(title)}<div class="body">{body}</div></section>'


def render_page(
    title: str,
    host: str,
    links: list[Link],
    links_file: str,
    problems: list[str] | None = None,
    tasks: list[Task] | tuple[Task, ...] = (),
    scanned_at: datetime | None = None,
    scan_problem: str = "",
    results: dict[str, Status] | None = None,
) -> str:
    content = ""
    if problems:
        items = "".join(f"<li>{escape(problem)}</li>" for problem in problems)
        content += _notice(
            "Links file error",
            "The links file has errors, so this page shows the last working version. "
            f"Fix these and reload:<ul>{items}</ul>",
        )
    if scan_problem:
        content += _notice("Scan problem", escape(scan_problem))

    if links:
        icons = "".join(_render_link(link, host) for link in sorted(links, key=lambda link: _group_order(link.group)))
        content += f'<section class="window services">{_bar("Services")}<ul class="body icons">{icons}</ul></section>'
    if tasks:
        projects, kinds = _render_projects(tasks, results or {})
        if any(kind for _, kind, _ in kinds):
            content += _render_status(kinds)
        content += projects
    if not links and not tasks:
        content += (
            '<p class="empty">No links yet. Run the scan, or add a service to '
            f"<code>{escape(links_file)}</code> and reload this page.</p>"
        )

    scan_text = f"Last scan {format_time(scanned_at)}" if scanned_at else "Not scanned yet."
    footer = (
        '<footer><span title="To scan now, run: sudo systemctl start pi-links-scan">'
        f"{escape(scan_text)}</span><span>{escape(host)}</span>"
        f'<span>{_count(len(links), "service")}</span><span>{_count(len(tasks), "job")}</span></footer>'
    )
    return (
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<meta name="color-scheme" content="dark"><link rel="icon" href="data:,">'
        f"<title>{escape(title)}</title><style>{STYLE}</style></head><body>"
        f'<div class="window shell"><header>{_bar(title, "h1")}</header><main class="mdi">{content}</main>{footer}</div>'
        f"<script>{SCRIPT}</script></body></html>"
    )
