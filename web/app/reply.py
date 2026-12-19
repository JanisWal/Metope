"""The reply format of the manager: questions, tasks and a status (KONZEPT-AGENTEN.md 9.3, 9.4, 9.5, 9.7; 15.11.2026).

Every AI writes the same markers, so nothing depends on one provider. The hub reads them strictly and cuts them out of
the text the user reads. Memory and read markers stay in memory.py; this module only knows the three new ones:

    <ask kind="choice|text" size="small|large">Question<option>Answer</option>...</ask>
    <task kind="bug|minor|major" title="..." from="user|idea">Context and acceptance criteria</task>   (from: 19.11.2026)
    <status level="green|yellow|red" title="A few words">One or two sentences</status>   (title optional)
    <task-edit id="12" kind="minor" title="...">New context</task-edit>   (19.11.2026; kind, title, context optional)
    <move id="12" to="Backgrounds/Dark"/>   (a plan to structure the files, autofolders.py; to="" = the top)
    <option recommended>...</option>        (inside <ask>: the answer the manager suggests, 22.11.2026)
    <decide>The answer for the role</decide>                     (the manager decided a role's question himself)
    <stuck recommend="again|accept|cancel">Plain explanation</stuck>   (the manager on a task that waits for a decision)

`parse` is a pure function: it knows no user, no project and no database. Whoever stores the result (a later module)
must save it under the project of the question and nowhere else. Anything that does not fit (unknown value, empty text,
too many, too long) is dropped or cut; the marker is removed from the text either way, so the user never reads raw tags.
Standard library only.
"""
import re
import unicodedata
from dataclasses import dataclass, field

MAX_ASKS = 3
# The manager splits a wish into small pieces and a list of bugs into one bug each; none of them may be lost (if the user names 30, all 30 count).
# Only a brake for an answer that runs away.
MAX_TASKS = 60
MAX_TITLE = 200
MAX_BODY = 4000
MAX_QUESTION = 1000
MAX_OPTIONS = 6
MAX_OPTION = 200
MAX_STATUS = 300
MAX_STATUS_TITLE = 60
ASK_KINDS = ("choice", "text")
ASK_SIZES = ("small", "large")
TASK_KINDS = ("bug", "minor", "major")
LEVELS = ("green", "yellow", "red")
LARGE_QUESTION = 300   # a question this long opens large even if the AI said small (KONZEPT 9.4)
MAX_DECIDE = 1000
MAX_STUCK = 1500
PICKS = ("again", "accept", "cancel")

_ASK = re.compile(r"<ask(\s[^<>]*)?>(.*?)</ask>", re.DOTALL)
_ENV = re.compile(r"<env>(.*?)</env>", re.DOTALL)
MAX_ENVS, MAX_ENV = 2, 300
_WORD = re.compile(r"[a-zäöüß0-9]+")
# Words that say nothing about what a bullet is about (German and English).
_FILLER = frozenset("der die das den dem des ein eine einen und oder mit ohne für auf in im an am zu bei von nach vor "
                    "the a an and or with without for on in at to of by from is are be".split())
_TASK = re.compile(r"<task(\s[^<>]*)?>(.*?)</task>", re.DOTALL)
_EDIT = re.compile(r"<task-edit(\s[^<>]*)?>(.*?)</task-edit>", re.DOTALL)
_OPENED = re.compile(r"<task(?:-edit)?(?=[\s>])")   # every opening of a task or task edit, readable or not
_STATUS = re.compile(r"<status(\s[^<>]*)?>(.*?)</status>", re.DOTALL)
_DEVICE = re.compile(r"<device(\s[^<>]*)?>(.*?)</device>", re.DOTALL)
_ICON = re.compile(r"<icon(\s[^<>]*)?>(.*?)</icon>", re.DOTALL)
_MOVE = re.compile(r"<move(\s[^<>]*?)/?>(?:\s*</move>)?")
MAX_MOVES = 1500
MAX_TARGET = 600
MAX_DEVICE_ASKS = 3
_OPTION = re.compile(r"<option(\s+recommended(?:=\"[^\"<>]*\")?)?\s*>(.*?)</option>", re.DOTALL)
_DECIDE = re.compile(r"<decide>(.*?)</decide>", re.DOTALL)
_STUCK = re.compile(r"<stuck(\s[^<>]*)?>(.*?)</stuck>", re.DOTALL)
_ATTR = re.compile(r"([a-z]+)=\"([^\"<>]*)\"")
# What does not show on a screen: control characters (but line breaks and tabs), invisible format characters (zero
# width, direction changes, the tag characters that spell hidden text), private and broken code points, odd line breaks.
_UNSEEN = ("Cc", "Cf", "Co", "Cs", "Zl", "Zp")


def visible(text: str) -> str:
    """The text as a person sees it on the screen: everything that does not show is removed, so text a model wrote can
    not carry words a person does not see when he reads or approves it, while the next model still reads them."""
    return "".join(c for c in text if c in "\n\t" or unicodedata.category(c) not in _UNSEEN)


@dataclass
class Ask:
    text: str
    kind: str                # "choice" (buttons plus a free field) or "text" (free field only)
    size: str                # "small" (answered in the tile) or "large" (opens big)
    options: list[str] = field(default_factory=list)
    recommended: int = -1    # the option marked as the suggestion (-1: none)


@dataclass
class Task:
    kind: str                # "bug", "minor" or "major"
    title: str
    body: str
    # "user": the user asked for it in the chat (the default); "idea": the AI's own suggestion, only when marked so.
    # 22.11.2026: Claude left `from` out on a clear wish, and three pieces waited for a yes the user never meant to give.
    origin: str = "user"


@dataclass
class Edit:
    item_id: int             # the number of a board item (the hub checks it is one of the question's project)
    kind: str = ""           # "" = unchanged
    title: str = ""
    body: str = ""           # the new context; "" = unchanged


@dataclass
class Status:
    level: str               # "green", "yellow" or "red"
    text: str
    title: str = ""          # a short headline (the status tile shows it in bold); may be empty


@dataclass
class Signals:
    text: str                # the answer without these markers
    asks: list[Ask] = field(default_factory=list)
    tasks: list[Task] = field(default_factory=list)
    status: Status | None = None   # the last valid one
    edits: list[Edit] = field(default_factory=list)   # changes to items the programmer has not started
    envs: list[str] = field(default_factory=list)     # what only the user can provide or do (<env>)
    decide: str = ""                                   # the manager's own answer to a role's question
    stuck: tuple[str, str] | None = None               # (recommended way, explanation) of a decision


def _attrs(raw: str | None) -> dict:
    return dict(_ATTR.findall(raw or ""))


def _line(value: str, limit: int) -> str:
    """One line: white space collapsed, cut at the limit."""
    return " ".join(value.split())[:limit]


def _block(value: str, limit: int) -> str:
    """Several lines allowed, cut at the limit."""
    return value.strip()[:limit]


def _ask(raw: str | None, inner: str) -> Ask | None:
    attrs = _attrs(raw)
    found = [(bool(mark), _line(o, MAX_OPTION)) for mark, o in _OPTION.findall(inner)]
    found = [(mark, o) for mark, o in found if o]
    text = _block(_OPTION.sub("", inner), MAX_QUESTION)
    if not text:
        return None
    options = list(dict.fromkeys(o for _, o in found))[:MAX_OPTIONS]
    marked = next((o for mark, o in found if mark), None)
    recommended = options.index(marked) if marked in options else -1
    kind = attrs.get("kind") if attrs.get("kind") in ASK_KINDS else ("choice" if options else "text")
    if kind == "choice" and not options:
        kind = "text"            # buttons without answers make no sense; the free field remains
    if kind == "text":
        options, recommended = [], -1
    size = attrs.get("size") if attrs.get("size") in ASK_SIZES else "small"
    if len(text) > LARGE_QUESTION or len(options) > 3:
        size = "large"
    return Ask(text, kind, size, options, recommended)


def parse(answer: str) -> Signals:
    """Cut questions, tasks and the status out of an answer and read them strictly."""
    answer = visible(answer)
    asks = [a for a in (_ask(raw, inner) for raw, inner in _ASK.findall(answer)) if a][:MAX_ASKS]
    tasks: list[Task] = []
    for raw, inner in _TASK.findall(answer):
        attrs = _attrs(raw)
        title, body = _line(attrs.get("title", ""), MAX_TITLE), _block(inner, MAX_BODY)
        if attrs.get("kind") in TASK_KINDS and title and len(tasks) < MAX_TASKS:
            tasks.append(Task(attrs["kind"], title, body, "idea" if attrs.get("from", "").strip().lower() == "idea" else "user"))
    status = None
    for raw, inner in _STATUS.findall(answer):
        attrs = _attrs(raw)
        level, text = attrs.get("level"), _line(inner, MAX_STATUS)
        if level in LEVELS and text:
            status = Status(level, text, _line(attrs.get("title", ""), MAX_STATUS_TITLE))
    edits: list[Edit] = []
    for raw, inner in _EDIT.findall(answer):
        attrs = _attrs(raw)
        if attrs.get("id", "").isdigit() and len(edits) < MAX_TASKS:
            kind = attrs.get("kind", "") if attrs.get("kind") in TASK_KINDS else ""
            edits.append(Edit(int(attrs["id"]), kind, _line(attrs.get("title", ""), MAX_TITLE), _block(inner, MAX_BODY)))
    envs = list(dict.fromkeys(e for e in (_line(x, MAX_ENV) for x in _ENV.findall(answer)) if e))[:MAX_ENVS]
    decided = next((d for d in (_block(x, MAX_DECIDE) for x in _DECIDE.findall(answer)) if d), "")
    stuck = None
    for raw, inner in _STUCK.findall(answer):
        pick, said = _attrs(raw).get("recommend", ""), _block(inner, MAX_STUCK)
        if said and stuck is None:
            stuck = (pick if pick in PICKS else "", said)
    text = _ENV.sub("", _EDIT.sub("", _STATUS.sub("", _TASK.sub("", _ASK.sub("", answer)))))
    text = _STUCK.sub("", _DECIDE.sub("", text)).strip()
    return Signals(text, asks, tasks, status, edits, envs, decided, stuck)


# What may stay in an answer once the hub took out everything it reads (its own tags: parse, memory.parse_answer,
# device_asks): Markdown and the HTML that Markdown and code talk use. Anything else that looks like machine text is
# something the hub did not understand, whatever form a model invents (run report 18.12.2026: answers of only
# "<tool_call>"): a lower-case tag, a special token, a [CONTROL] word, a JSON tool call. Code in backticks is shown text.
_CODE = re.compile(r"```.*?(?:```|\Z)|`[^`\n]*`", re.S)
_TAG = re.compile(r"</?([a-z][\w:.-]*)(?=[\s=/>])[^<>]{0,300}>")
_SPECIAL = re.compile(r"<\|[^<>\n]{1,40}\|>|<｜[^<>\n]{1,40}｜>|\[/?[A-Z][A-Z_]{2,30}\]")
_CALL_JSON = re.compile(r'\{\s*"(?:name|function|tool|tool_name)"\s*:\s*"[^"\n]{1,80}"\s*,\s*"(?:arguments|parameters|input|args)"\s*:')
_SHOWN_TAGS = frozenset(
    "a abbr b blockquote body br button caption code col dd del details dfn div dl dt em fieldset figure footer form h1 "
    "h2 h3 h4 h5 h6 head header hr html i iframe img input ins kbd label legend li link main mark meta nav ol option p "
    "picture pre q s samp script section select small source span strong style sub summary sup svg table tbody td "
    "template textarea tfoot th thead title tr u ul var video".split())
# A chat answer that says it puts something on the board now, while the hub read no item from it (German, English).
_ACTING = re.compile(r"\b(?:lege|setze|trage)\b[^.\n:]{0,60}?(?:\b(?:punkte?|tasks?|aufgaben?|einträge?)\b[^.\n:]{0,40}?"
                     r"\b(?:an|ein)\b|\b(?:aufs|auf\s+das|ans|ins)\s+board\b)|\bI(?:'ll| will| am)?\s+(?:now\s+)?"
                     r"(?:add|put|create)(?:ing)?\b[^.\n]{0,60}?\b(?:board|tasks?|items?)\b", re.I)
_LETTER = re.compile(r"\w")


def foreign(text: str) -> bool:
    """Is there machine text in `text` that the hub does not read (_SHOWN_TAGS, _SPECIAL, _CALL_JSON), outside code?"""
    shown = _CODE.sub("", text or "")
    return (any(name.lower() not in _SHOWN_TAGS for name in _TAG.findall(shown))
            or bool(_SPECIAL.search(shown) or _CALL_JSON.search(shown)))


def _readable(text: str) -> bool:
    """Is there text for a person in it once the machine text the hub does not read is taken out?"""
    shown = _SPECIAL.sub("", _CALL_JSON.sub("", _CODE.sub("", text)))
    shown = _TAG.sub(lambda m: m.group(0) if m.group(1).lower() in _SHOWN_TAGS else "", shown)
    return bool(_LETTER.search(shown))


def unusable(answer: str, chat: bool = False, understood: str | None = None, strict: bool = True) -> str:
    """Why an answer that came back fine can not be used, the same for every AI: "empty" (nothing to read), "markup"
    (machine text left that the hub does not read, `foreign`: what the model meant to do did not happen) or, for a
    `chat` answer without any board item, edit or question, "announced" (it ends on a colon) or "acting" (it says it
    puts something on the board now). `understood`: the answer without everything the hub reads, if the caller took
    out more than parse() does (the memory tags). Not `strict` (a chat answer that was already asked again): machine
    text next to real text for a person is shown rather than lost (an XML example without backticks); it still counts
    if nothing else is left or the text only announces what the machine text was meant to do. "" if it can be used."""
    text = visible(answer or "")
    if not _LETTER.search(text):
        return "empty"
    got = parse(text)
    if len(_OPENED.findall(text)) > len(got.tasks) + len(got.edits):
        return ""   # board items it wrote unreadably: asked for in their own words (broken_tasks, TASK_FORMAT_NOTE)
    rest = got.text if understood is None else visible(understood)
    plain = not (got.tasks or got.edits or got.asks)
    talk = ("announced" if rest.rstrip().endswith(":") else "acting" if _ACTING.search(_CODE.sub("", rest)) else "")
    if foreign(rest) and (strict or not chat or not _readable(rest) or plain and talk):
        return "markup"
    return talk if chat and plain else ""


def broken_tasks(answer: str) -> int:
    """How many <task …> or <task-edit …> openings parse() could not read (no closing tag, no known kind, no title,
    no item number). Small models write the opening in backticks and never close it (Mistral, 27.11.2026), or only
    name the tag and claim the items exist. 0: everything named was readable."""
    got = parse(answer)
    return max(0, len(_OPENED.findall(answer)) - len(got.tasks) - len(got.edits))


def _words(text: str) -> set[str]:
    """The meaningful words of a short text: numbers always ("Schritt 1" is not "Schritt 2"), other words without the
    filler and by their first five letters ("Ziffern" and "Ziffer", "Eingabe" and "Eingaben" are one word)."""
    return {w if w.isdigit() else w[:5] for w in _WORD.findall((text or "").lower())
            if w.isdigit() or (w not in _FILLER and len(w) > 1)}


def same(a: str, b: str) -> bool:
    """Do two short texts have the same meaningful words (filler, case and word endings aside)?"""
    wa, wb = _words(a), _words(b)
    return wa == wb if wa or wb else (a or "").strip().lower() == (b or "").strip().lower()


def similar(a: str, b: str, threshold: float = 0.6) -> bool:
    """Do two short texts (bullets, questions) say the same (six bullets "scroll the display to the
    end")? The share of their meaningful words they have in common, measured on the shorter one."""
    wa, wb = _words(a), _words(b)
    if not wa or not wb:
        return (a or "").strip().lower() == (b or "").strip().lower()
    na, nb = {w for w in wa if w.isdigit()}, {w for w in wb if w.isdigit()}
    if na and nb and na != nb:                         # "Schritt 1 ..." and "Schritt 2 ...": two pieces
        return False
    if min(len(wa), len(wb)) < 2:                      # one word says too little: then only the same words count
        return wa == wb
    shared = len(wa & wb)
    return shared >= 2 and shared / min(len(wa), len(wb)) >= threshold


def device_asks(answer: str) -> tuple[str, list[tuple[str, str, str]]]:
    """The manager's requests for actions on devices, <device name="NAME" action="ACTION">why</device> (17.11.2026;
    they wait for the user's yes unless the device lets them run without, devices.request_action): (text without them, [(name, action, reason)])."""
    asks = []
    for raw, inner in _DEVICE.findall(answer):
        attrs = _attrs(raw)
        name, action = _line(attrs.get("name", ""), 60), attrs.get("action", "")
        if name and re.fullmatch(r"[a-z_]{1,30}", action) and len(asks) < MAX_DEVICE_ASKS:
            asks.append((name, action, _line(inner, 300)))
    return _DEVICE.sub("", answer).strip(), asks


def icons(answer: str) -> list[tuple[str, str]]:
    """Pictograms the AI chose for devices in a status round, <icon device="NAME">dev_x</icon>: [(name, icon)]."""
    return [(_line(_attrs(raw).get("device", ""), 60), _line(inner, 40)) for raw, inner in _ICON.findall(answer)][:20]


def moves(answer: str) -> tuple[str, list[tuple[int, str]]]:
    """A plan to structure the files (autofolders.py): (text without the markers, [(row id, target)]), the target as
    the AI wrote it ("folder/folder", "" = the top; autofolders checks it). Ids are digits only; the first move of an
    id counts; a move without `to` is left out."""
    found: dict[int, str] = {}
    for raw in _MOVE.findall(answer):
        attrs = _attrs(raw)
        target = _line(attrs.get("to", ""), MAX_TARGET).strip("/ ")
        if attrs.get("id", "").isdigit() and "to" in attrs and len(found) < MAX_MOVES:
            found.setdefault(int(attrs["id"]), target)
    return _MOVE.sub("", answer).strip(), list(found.items())
