"""Pixel icons for services, drawn on a 22 by 22 grid."""

from __future__ import annotations

import re

from .config import DEFAULT_GROUP, ICON_NAMES, Link

_SHAPES = {
    "screen": (("#000", "M1 3h20v14H1zM7 18h8v2H7z"), ("#a9b3b5", "M2 4h18v12H2z"), ("#24474f", "M3 5h16v10H3z"),
               ("#f3c969", "M9 7h2v1h1v1h1v2h-1v1h-1v1H9z")),
    "download": (("#000", "M2 2h18v18H2z"), ("#c9584a", "M3 3h16v16H3z"),
                 ("#f0f2ee", "M5 3h1v2H5zM9 3h1v2H9zM13 3h1v2h-1zM17 3h1v2h-1zM5 17h1v2H5zM9 17h1v2H9zM13 17h1v2h-1zM17 17h1v2h-1z"
                  "M10 6h2v5h3v1h-1v1h-1v1h-1v1h-2v-1H9v-1H8v-1H7v-1h3z")),
    "film": (("#000", "M2 5h18v14H2z"), ("#8f79c4", "M3 9h16v9H3z"),
             ("#f0f2ee", "M3 6h3v2H3zM9 6h3v2H9zM15 6h3v2h-3zM9 11h2v1h1v1h1v1h-1v1h-1v1H9z")),
    "chart": (("#000", "M2 2h18v18H2z"), ("#e8ebe6", "M3 3h16v16H3z"), ("#d97a35", "M5 12h3v6H5z"),
              ("#3f86a8", "M9 8h3v10H9z"), ("#4d9a62", "M13 5h3v13h-3z")),
    "network": (("#a9b3b5", "M10 7h2v5h-2zM4 11h14v2H4zM4 12h2v4H4zM16 12h2v4h-2z"),
                ("#000", "M7 1h8v7H7zM1 14h8v7H1zM13 14h8v7h-8z"),
                ("#5fb3d4", "M8 2h6v5H8zM2 15h6v5H2zM14 15h6v5h-6z")),
    "shield": (("#000", "M3 2h16v10h-1v3h-2v2h-2v2h-2v1h-2v-1H8v-2H6v-2H4v-3H3z"),
               ("#4d9a62", "M4 3h14v8h-1v3h-2v2h-2v2h-4v-2H7v-2H5v-3H4z"), ("#f0f2ee", "M6 8h10v2H6z")),
    "paper": (("#000", "M4 1h14v20h-2v-1h-2v1h-2v-1h-2v1H8v-1H6v1H4z"), ("#e8ebe6", "M5 2h12v17H5z"),
              ("#59666a", "M7 5h8v1H7zM7 8h8v1H7zM7 11h5v1H7zM11 15h4v2h-4z")),
    "house": (("#000", "M10 1h2v1h2v2h2v2h2v2h2v3h-2v9H4v-9H2V8h2V6h2V4h2V2h2z"),
              ("#d97a35", "M10 2h2v2h2v2h2v2h2v2H4V8h2V6h2V4h2z"), ("#e8ebe6", "M5 10h12v9H5z"),
              ("#24474f", "M7 12h3v3H7zM12 12h3v7h-3z")),
    "folder": (("#000", "M2 4h8v2h10v13H2z"), ("#b98b2e", "M3 5h6v2h10v2H3z"), ("#f3c969", "M3 9h16v9H3z")),
    "photo": (("#000", "M2 3h18v16H2z"), ("#e8ebe6", "M3 4h16v14H3z"), ("#5fb3d4", "M4 5h14v10H4z"),
              ("#f3c969", "M13 6h3v3h-3z"), ("#4d9a62", "M4 13h2v-2h2V9h2v2h2v2h6v2H4z")),
    "window": (("#000", "M2 3h18v16H2z"), ("#a9b3b5", "M3 4h16v14H3z"), ("#3a3ab0", "M4 5h14v2H4z"),
               ("#0b0b0b", "M4 8h14v9H4z"), ("#f0f2ee", "M6 10h7v1H6zM6 12h9v1H6zM6 14h5v1H6z")),
}
assert set(_SHAPES) == set(ICON_NAMES)

_WORDS = (
    ("screen", "plex jellyfin emby kodi"),
    ("film", "stremio film movie radarr sonarr"),
    ("download", "youtube download torrent transmission"),
    ("chart", "grafana influx prometheus uptime netdata monitor"),
    ("shield", "pi-hole pihole adguard vpn wireguard firewall"),
    ("network", "ntop router network switch unifi"),
    ("paper", "receipt invoice document paperless notes wiki"),
    ("photo", "photo immich"),
    ("folder", "file nextcloud syncthing backup"),
    ("house", "home assistant homeassistant node-red"),
)
_GROUPS = {"media": "screen", "monitoring": "chart", "network": "network", "downloads": "download",
           "files": "folder", "photos": "photo", "home": "house"}


def icon_name(link: Link) -> str:
    """The icon set in links.toml, else one that suits the name or group."""
    if link.icon:
        return link.icon
    name = link.name.lower()
    for icon, words in _WORDS:
        if any(re.search(rf"\b{re.escape(word)}", name) for word in words.split()):
            return icon
    group = "" if link.group == DEFAULT_GROUP else link.group.lower()
    return _GROUPS.get(group, "window")


def icon_svg(name: str) -> str:
    paths = "".join(f'<path fill="{fill}" d="{shape}"/>' for fill, shape in _SHAPES[name])
    return f'<svg aria-hidden="true" width="44" height="44" viewBox="0 0 22 22" shape-rendering="crispEdges">{paths}</svg>'
