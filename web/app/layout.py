"""Page shell and the small template engine used by every view (see catalogue part 3)."""
import functools
import hashlib
import html
import os
import re
from pathlib import Path

from . import i18n
from .icons import icon

REPO_URL = "https://github.com/JanisWal/Metope"
STATIC_DIR = Path(__file__).parent / "static"


@functools.lru_cache(maxsize=None)
def static_url(name: str) -> str:
    """URL of a file in /static with a content hash, e.g. /static/core.js?v=1a2b3c4d5e.

    Cloudflare and browsers keep static files for hours. A changed file gets a new URL, so a
    page never mixes old and new scripts (an old dashboard.js next to a new core.js broke the
    settings drawer). Files do not change while the container runs, so the hash is cached.
    """
    digest = hashlib.sha256((STATIC_DIR / name).read_bytes()).hexdigest()[:10]
    return f"/static/{name}?v={digest}"

# theme.js runs before the first paint (no defer): it applies the saved theme (no flash) and switches off the
# entrance animation after a reload we triggered ourselves. No page has inline script: the content security
# policy (main.py) allows scripts from /static only.
SHELL = """<!doctype html>
<html lang="%LANG%">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%TITLE% – Metope</title>
<link rel="icon" href="%ICON_SVG%" type="image/svg+xml">
<link rel="icon" href="%ICON_PNG%" sizes="48x48" type="image/png">
<link rel="apple-touch-icon" href="%ICON_TOUCH%">
<meta name="theme-color" content="#EFDCC6" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#1F1713" media="(prefers-color-scheme: dark)">
<script src="%THEME_JS%"></script>
<link rel="stylesheet" href="%APP_CSS%">
%STYLES%
<script src="%CORE_JS%" defer></script>
%SCRIPTS%
</head>
<body class="%BODY_CLASS%">
<div class="orbs" aria-hidden="true"><i></i><i></i><i></i></div>
<header class="topbar">
  <a class="brand" href="%REPO_URL%" target="_blank" rel="noopener noreferrer" aria-label="%t.brand_link%">Metope</a>
  %TOP_LEFT%
  %TOP_CENTER%
  %TOP_RIGHT%
</header>
%NOTICE%
<main>
%BODY%
</main>
<button id="theme-toggle" class="icon-button theme-fab" type="button" aria-label="%t.theme_toggle%">
  %MOON%
  %SUN%
</button>
<template id="pw-tpl"><button class="icon-btn pw-eye" type="button" aria-pressed="false" aria-label="%t.pw_show%" data-tip="%t.pw_show%" data-show="%t.pw_show%" data-hide="%t.pw_hide%">%EYE%%EYE_OFF%</button></template>
</body>
</html>"""

_PLACEHOLDER = re.compile(r"%(t\.[a-z_]+|[A-Z_]+)%")


def esc(text: str) -> str:
    """Escape for HTML text and attribute values."""
    return html.escape(text, quote=True)


def error_line(text: str) -> str:
    """The error line a server-built page shows above its form ("" for no text)."""
    return f'<p class="error" role="alert">{esc(text)}</p>' if text else ""


def fill(template: str, lang: str = "de", **values: str) -> str:
    """Replace placeholders in one pass.

    `%NAME%` is replaced by the keyword value of that name (HTML as given, escape user text
    yourself), `%t.key%` by the escaped translation of `key` in `lang`. Inserted values are
    not scanned again, so user text such as a project named "%BODY%" cannot inject anything.
    Unknown upper-case placeholders stay as they are, an unknown translation key raises KeyError.
    """

    def replace(match: re.Match) -> str:
        name = match.group(1)
        if name.startswith("t."):
            return esc(i18n.t(lang, name[2:]))
        return str(values.get(name, match.group(0)))

    return _PLACEHOLDER.sub(replace, template)


def notice(lang: str) -> str:
    """The server's own notice under the top bar (a test server, say): the text is in HUB_NOTICE_DE / HUB_NOTICE_EN of
    the server's environment, so it is the owner's and never part of the code; nothing set = nothing shown."""
    text = (os.environ.get(f"HUB_NOTICE_{lang.upper()}") or os.environ.get("HUB_NOTICE_DE")
            or os.environ.get("HUB_NOTICE_EN") or "").strip()
    return f'<p class="site-notice" role="note">{esc(text)}</p>' if text else ""


def page(
    title: str,
    body: str,
    lang: str = "de",
    *,
    top_right: str = "",
    top_center: str = "",
    top_left: str = "",
    scripts: tuple[str, ...] = (),
    styles: tuple[str, ...] = (),
    body_class: str = "",
) -> str:
    """Wrap a body in the shell. `title` is plain text, `body`, `top_right` and `top_center` are HTML
    (`top_center` sits in the top bar at the golden section, e.g. the name of a project).

    `styles` and `scripts` are file names in /static (loaded after app.css and core.js).
    """
    return fill(
        SHELL,
        lang,
        LANG=lang,
        TITLE=esc(title),
        APP_CSS=static_url("app.css"),
        CORE_JS=static_url("core.js"),
        THEME_JS=static_url("theme.js"),
        ICON_SVG=static_url("icon.svg"),
        ICON_PNG=static_url("icon-48.png"),
        ICON_TOUCH=static_url("icon-180.png"),
        STYLES="\n".join(f'<link rel="stylesheet" href="{static_url(name)}">' for name in styles),
        SCRIPTS="\n".join(f'<script src="{static_url(name)}" defer></script>' for name in scripts),
        BODY_CLASS=esc(body_class),
        TOP_RIGHT=top_right,
        TOP_CENTER=top_center,
        TOP_LEFT=top_left,
        BODY=body,
        NOTICE=notice(lang),
        REPO_URL=REPO_URL,
        MOON=icon("moon", "i-moon"),
        SUN=icon("sun", "i-sun"),
        EYE=icon("eye", "i-eye"),
        EYE_OFF=icon("eye_off", "i-eye-off"),
    )
