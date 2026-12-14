"""HTML of the dashboard: project tiles on pages, page dots and the project dialogs."""
import time

from . import i18n, managerpage, projectform, projectpage, projects
from .icons import icon
from .layout import esc, fill
from .projects import PAGE_SIZE, Project  # 6 per page: 2 rows x 3 columns
from .users import User

SCRIPTS = ("motion.js", "sortable.js", "dashboard.js", "pages.js")
STYLES = ("dashboard.css",)

DASHBOARD = """<div class="dash">
  <h1 class="greeting" id="greeting" data-morning="%t.greet_morning%" data-noon="%t.greet_noon%"
      data-evening="%t.greet_evening%" data-night="%t.greet_night%" data-name="%NAME%">%t.greet_fallback%, %NAME%</h1>
  <div class="pages" id="pages" data-size="%SIZE%" data-current="%CURRENT%">
    <template id="arrow-left">%ARROW_LEFT%</template><template id="arrow-right">%ARROW_RIGHT%</template>
    <div class="track" id="track" style="--page:%PAGE_INDEX%">
    %GRIDS%
    </div>
  </div>
  %PAGER%
</div>
<div class="edge edge-left" aria-hidden="true">%EDGE_LEFT%</div>
<div class="edge edge-right" aria-hidden="true">%EDGE_RIGHT%</div>
<dialog class="dialog" id="create-dialog">
  <form method="post" action="/projects" novalidate data-msg-required="%t.msg_required%" data-msg-email="%t.msg_email%">
    <h2>%t.new_project%</h2>
    %CREATE_FIELDS%
    %CREATE_ACTIONS%
  </form>
  <div class="import-box">
    <input type="file" id="import-file" accept=".hubproject,.zip,application/zip,application/octet-stream" hidden>
    <p class="muted" id="import-note" role="status" hidden data-uploading="%t.import_uploading%"
       data-building="%t.import_building%" data-code="%t.import_code%" data-failed="%t.import_failed%"
       data-failed-bad_zip="%t.import_failed_bad_zip%" data-failed-bad_format="%t.import_failed_bad_format%"
       data-failed-newer="%t.import_failed_newer%" data-failed-unsafe="%t.import_failed_unsafe%"
       data-failed-too_big="%t.import_failed_too_big%" data-failed-disk="%t.import_failed_disk%"
       data-failed-busy="%t.import_failed_busy%" data-failed-code="%t.import_failed_code%"></p>
  </div>
</dialog>
<dialog class="dialog" id="edit-dialog">
  <form novalidate data-msg-required="%t.msg_required%" data-msg-email="%t.msg_email%">
    <h2>%t.edit_project%</h2>
    %EDIT_FIELDS%
    <p class="error" id="edit-error" role="alert" hidden>%t.err_network%</p>
    %EDIT_ACTIONS%
  </form>
</dialog>
<dialog class="dialog danger" id="delete-dialog">
  <div data-step="1">
    <h2>%t.confirm_delete%</h2>
    <p class="muted" id="delete-name"></p>
    <div class="actions">
      <button type="button" data-close autofocus>%t.cancel%</button>
      <button class="danger-btn del" type="button" data-yes>%t.yes%</button>
    </div>
  </div>
  <form data-step="2" hidden novalidate data-msg-required="%t.msg_required%" data-msg-email="%t.msg_email%">
    <h2>%t.reauth%</h2>
    <label>%t.email%<input type="email" value="%EMAIL%" readonly autocomplete="username"></label>
    <label>%t.password%<input type="password" name="password" required autocomplete="current-password"></label>
    <p class="error" id="delete-error" role="alert" hidden>%t.wrong_password%</p>
    <div class="actions">
      <button type="button" data-close>%t.cancel%</button>
      <button class="danger-btn del" type="submit">%t.delete_now%</button>
    </div>
  </form>
</dialog>"""


TITLE_WORDS = 6   # a title in a tile sentence is cut after this many words: one or two short sentences, never more


def _short(title: str) -> str:
    words = title.split()
    return " ".join(words[:TITLE_WORDS]) + ("\u2026" if len(words) > TITLE_WORDS else "")


def _sentences(tile, lang: str) -> list[tuple[str, str]]:
    """At most two short sentences about where the project stands, each with its tone (for its colour): what is
    worked on now or waits, else what is planned, then what was done last. What waits for the user is the chip."""
    t = lambda key, **kw: i18n.t(lang, key, **kw)
    said = []
    if tile.doing:
        key = "tile_held" if tile.held else "tile_doing_" + tile.stage
        said.append(("held" if tile.held else "doing", t(key, title=_short(tile.doing))))
    elif tile.open:
        said.append(("plain", t("tile_queue_one") if tile.open == 1 else t("tile_queue", n=tile.open)))
    if len(said) < 2 and tile.done:
        said.append(("plain", t("tile_done", title=_short(tile.done))))
    return said or [("plain", t("tile_empty"))]


def _state(tile, waiting: int, lang: str, now: int) -> str:
    """The changing part of a tile (swapped by the page's timer): lamp, the sentences, the foot, "For you"."""
    if tile is None:
        return ""
    lamp_label = esc(i18n.t(lang, "status_lamp_" + tile.lamp))
    says = "".join(f'<span class="tile-say {tone}">{esc(text)}</span>' for tone, text in _sentences(tile, lang))
    foot = " \u00b7 ".join(x for x in (i18n.t(lang, "tile_open", n=tile.open) if tile.open else "",
                                        managerpage.ago(lang, tile.last, now) if tile.last else "") if x)
    chip = (f'<span class="tile-you">{esc(i18n.t(lang, "station_me"))}<b>{waiting}</b></span>' if waiting else "")
    return (f'{chip}<p class="tile-says"><span class="m-lamp lamp-{tile.lamp}" role="img" aria-label="{lamp_label}">'
            f'</span>{says}</p>' + (f'<p class="tile-foot">{esc(foot)}</p>' if foot else ""))


def _project_tile(project: Project, name: str, index: int, lang: str, tile=None, waiting: int = 0,
                  now: int = 0) -> str:
    """The name opens name, description and delete (dashboard.js); anywhere else opens the project."""
    return (
        f'<article class="tile glass" data-id="{project.id}" style="--i:{index}">'
        f'<a class="tile-link" href="/projects/{name}" draggable="false" aria-label="{esc(project.name)}"></a>'
        f'<button class="tile-name" type="button" data-id="{project.id}" data-description="{esc(project.description)}"'
        f' data-tip="{esc(i18n.t(lang, "edit_project"))}">{esc(project.name)}</button>'
        f'<div class="tile-live" id="tile-live-{project.id}">{_state(tile, waiting, lang, now)}</div>'
        "</article>"
    )


def _plus_tile(index: int, lang: str, first_project: bool) -> str:
    hint = f'<span class="plus-hint">{esc(i18n.t(lang, "first_project"))}</span>' if first_project else ""
    return (
        f'<button class="tile plus" id="new-project" type="button" style="--i:{index}" '
        f'aria-label="{esc(i18n.t(lang, "new_project"))}">'
        f'<span class="plus-sign" aria-hidden="true"></span>{hint}</button>'
    )


def _grids(pages: list[list[Project]], names: dict, first_project: bool, lang: str, tiles: dict, waiting: dict,
           now: int) -> str:
    """One grid of 6 slots per page. All pages are in the document; pages.js slides between them.

    The "+" tile sits on the first page with a free slot (`pages` already ends with an empty
    page when every page is full).
    """
    plus_on = next(n for n, page in enumerate(pages) if len(page) < PAGE_SIZE)
    grids = []
    for n, page in enumerate(pages):
        cells = [_project_tile(p, names[p.id], i, lang, tiles.get(p.id), waiting.get(p.id, 0), now) for i, p in enumerate(page)]
        if n == plus_on:
            cells.append(_plus_tile(len(cells), lang, first_project))
        cells += ['<div class="tile ghost" aria-hidden="true"></div>'] * (PAGE_SIZE - len(cells))
        grids.append(f'<div class="grid" data-page="{n + 1}">{"".join(cells)}</div>')
    return "\n    ".join(grids)


def _pager(lang: str, page: int, pages: int) -> str:
    """Page dots and arrows. Always present (hidden for one page): pages.js redraws it while a
    tile is dragged to a new page, using the texts in the data attributes."""

    def arrow(target: int, name: str, label: str) -> str:
        if 1 <= target <= pages:
            return (
                f'<a class="pager-arrow" href="/?page={target}" data-page="{target}" '
                f'aria-label="{esc(label)}">{icon(name)}</a>'
            )
        return f'<span class="pager-arrow off" aria-hidden="true">{icon(name)}</span>'

    dots = "".join(
        f'<a class="dot{" active" if n == page else ""}" href="/?page={n}" data-page="{n}" '
        f'aria-label="{esc(i18n.t(lang, "page_n", n=n))}"{" aria-current=page" if n == page else ""}></a>'
        for n in range(1, pages + 1)
    )
    prev_label, next_label = i18n.t(lang, "page_prev"), i18n.t(lang, "page_next")
    return (
        f'<nav class="pager" id="pager"{" hidden" if pages < 2 else ""} '
        f'aria-label="{esc(i18n.t(lang, "pages_nav"))}" data-label-prev="{esc(prev_label)}" '
        f'data-label-next="{esc(next_label)}" data-label-page="{esc(i18n.t(lang, "page_n", n="{n}"))}">'
        f'{arrow(page - 1, "triangle_left", prev_label)}<span class="dots">{dots}</span>'
        f'{arrow(page + 1, "triangle_right", next_label)}</nav>'
    )


def render(user: User, layout: list[list[Project]], page: int, first_project: bool, tiles: dict | None = None) -> str:
    """Dashboard body. `layout` are the user's pages of projects (see projects.layout).

    When every page is full (or there are no projects) one more page is added for the
    "+" tile. `page` is the page to show (1, 2, ...), limited to the pages that exist.
    """
    lang = user.language
    pages = [list(p) for p in layout]
    if all(len(p) >= PAGE_SIZE for p in pages):
        pages.append([])
    page = min(max(page, 1), len(pages))
    return fill(
        DASHBOARD,
        lang,
        NAME=esc(user.name),
        EMAIL=esc(user.email),
        SIZE=str(PAGE_SIZE),
        CURRENT=str(page),
        PAGE_INDEX=str(page - 1),
        ARROW_LEFT=icon("triangle_left"),
        ARROW_RIGHT=icon("triangle_right"),
        GRIDS=_grids(pages, projects.addresses(user.id), first_project, lang, tiles or {},
                    {p.id: projectpage.for_you(user.id, p.id) for page_ in pages for p in page_}, int(time.time())),
        EDIT_FIELDS=projectform.fields(lang),
        EDIT_ACTIONS=projectform.actions(lang, "save", "delete_project", "trash", 'data-delete'),
        PAGER=_pager(lang, page, len(pages)),
        EDGE_LEFT=icon("triangle_left"),
        EDGE_RIGHT=icon("triangle_right"),
        CREATE_FIELDS=projectform.fields(lang),
        CREATE_ACTIONS=projectform.actions(lang, "create", "project_import", "upload", 'id="import-open"'),
    )
