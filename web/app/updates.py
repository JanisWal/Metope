"""Updates from the page.

A hub installed with install.sh knows where its code comes from (HUB_SOURCE in .env) and which version it runs
(web/app/VERSION, written by deploy/steps/30-code.sh: commit, date and release number). Only releases count: tags
vX.Y.Z of the source. This module asks the source for its newest release (at most once a day by itself, or when the
owner asks) and says whether it is newer. The update itself is a host job (hubctl `update`): it fetches the release,
checks its signature against the installed keys and runs that version's own steps, as update.sh would.
"""
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import db

VERSION_FILE = Path(__file__).parent / "VERSION"
CHECK_SECONDS = 24 * 3600
_GITHUB = re.compile(r"https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?")
_COMMIT = re.compile(r"[0-9a-f]{40}")
_RELEASE = re.compile(r"v?(\d{1,4})\.(\d{1,4})\.(\d{1,6})")
_KEY = "update.latest"


def source() -> str:
    return os.environ.get("HUB_SOURCE", "").strip()


def allowed() -> bool:
    """Can this hub update itself from the page? Only with a source on GitHub (the first hub has none: it is updated
    from its own clone)."""
    return bool(_GITHUB.fullmatch(source()))


def number(version: str) -> tuple[int, ...] | None:
    """A release number as a tuple to compare ("0.1.1000" or "v0.1.1000"), or None."""
    found = _RELEASE.fullmatch(version or "")
    return tuple(int(part) for part in found.groups()) if found else None


def installed() -> dict | None:
    """{"commit", "date", "number"} of the running code, or None (installed without Git). The number comes from the
    file VERSION; it names the release the code belongs to and decides whether a release is newer."""
    try:
        commit, date, *rest = VERSION_FILE.read_text().split()
    except (OSError, ValueError):
        return None
    release = rest[0] if rest and number(rest[0]) and not rest[0].startswith("v") else ""
    return {"commit": commit, "date": date, "number": release} if _COMMIT.fullmatch(commit) else None


def _ask(url: str, timeout: float) -> dict:
    request = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "metope"})
    with urllib.request.urlopen(request, timeout=timeout) as answer:
        return json.loads(answer.read(200_000))


def _fetch(ask, timeout: float = 6.0) -> dict | str:
    """The newest release of the source, from GitHub's public interface: {"version": "0.1.1001"}, or why not (a short
    text). A source without releases answers "none"."""
    found = _GITHUB.fullmatch(source())
    if not found:
        return "source"
    owner, repo = found.groups()
    try:
        tags = [str(tag["name"]) for tag in ask(f"https://api.github.com/repos/{owner}/{repo}/tags?per_page=100", timeout)]
    except urllib.error.HTTPError as problem:
        return f"HTTP {problem.code}"
    except Exception as problem:
        return type(problem).__name__
    releases = sorted((number(tag), tag) for tag in tags if tag.startswith("v") and number(tag))
    return {"version": releases[-1][1][1:]} if releases else "none"


def latest(force: bool = False, now: float | None = None, ask=None) -> dict | None:
    """{"version", "checked"} of the newest release (with "failed": why the last question failed), asked at most once a day unless `force`; None when it was
    never found. A failed question keeps what was known and tries again on the next day."""
    if not allowed():
        return None
    now = time.time() if now is None else now
    with db.connect() as conn:
        row = conn.execute("SELECT value FROM server_settings WHERE key = ?", (_KEY,)).fetchone()
    known = json.loads(row["value"]) if row else None
    if known and "commit" in known:   # stored before releases counted (until 14.01.2027): ask again
        known = None
    if known and not force and now - known.get("checked", 0) < CHECK_SECONDS:
        return known if known.get("version") or known.get("failed") else None
    fresh = _fetch(ask or _ask)
    if isinstance(fresh, dict):
        stored = {**fresh, "checked": now}
    else:   # the question failed: what was known stays, marked with the reason so the page does not call it current
        stored = {**{k: v for k, v in (known or {}).items() if k not in ("checked", "failed")}, "checked": now, "failed": fresh}
    with db.connect() as conn:
        conn.execute("INSERT INTO server_settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                     (_KEY, json.dumps(stored)))
    return stored if stored.get("version") or stored.get("failed") else None


def available(newest: dict | None, current: dict | None) -> bool:
    """Is there a newer release than what runs? Without a known own release number any release counts."""
    if not newest or newest.get("failed") or not number(newest.get("version", "")):
        return False
    own = number((current or {}).get("number", ""))
    return own is None or number(newest["version"]) > own
