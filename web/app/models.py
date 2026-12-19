"""Which models each user's AI offers, asked for by the runner once a day (a new model of an AI must
appear in the drop-down by itself, without an update). Standard library only.

The runner asks each connected AI with the user's own credential (runner/models.py: Claude and Mistral `GET /v1/models`,
ChatGPT through Codex itself) and reports the raw list. Here it becomes catalog models (`normalize`, per provider) and
is kept per user (table ai_models). The catalog of a provider (catalog.py, server_settings) is the union of what all its
users were offered, with the starting list's names, hints and role starts where a model is still there; while nobody's
list has arrived, the starting list (catalog.SEED) holds. Each user sees and can choose only his own (`permits`,
`allowed`); a model that left his list falls back to the role's start or the AI's default (agents._choice).

A further AI (ai_link, "custom-N") keeps its list per connection and user; it never goes into the shared catalog. Its
models are "own-N.<hash of the remote name>" (`own_id`), "own-N" is the connection's standard model. The runner adds what
a public model directory knows (runner/models.py); a model is only left out when it is clearly no chat model.
"""
import hashlib
import json
import re
import sqlite3
import time
from collections import Counter
from dataclasses import dataclass

from . import ai_link, aichoice, catalog, db, netaddresses

FETCHABLE = ("claude", "mistral", "chatgpt")    # plus every connected further AI, one list per connection
# Not for a chat: by the id, or what the directory says it is. Cautious on purpose: in doubt a model stays.
_NO_CHAT = re.compile(r"embed|rerank|retriever|moderation|guard|content-safety|topic-control|(^|[-_/])(tts|asr|ocr|pii)([-_/]|$)"
                      r"|transcri|whisper|nvclip|(^|/)bge-|text-to-image|detector", re.I)
_NO_CHAT_TYPES = ("embedding", "rerank", "tts", "asr", "image", "audio")
OWN_MAX = 300             # models kept per further AI
PER_STRENGTH = 3          # models of each strength in a shortened list (the user's setting "ai.lists", default on)
LISTS = "ai.lists"        # agent_settings: "full" = every model under its whole name, else shortened
# chat-capable, but made for one job: never in a shortened list
_SPECIAL = re.compile(r"translate|decision|decider|calibration|reward|safety|(^|[-_/])(image|audio|search)([-_:]|$)", re.I)
COMMON = 20               # offers in the public directory count up to this: how many use a model, newer breaks ties
# parts of a model's id that say nothing to a person: sizes, dates, "instruct" and the like
_SIZE = re.compile(r"[eax]?\d+(\.\d+)?[bm]|\d+x\d+b", re.I)
_FILLER = re.compile(r"it|instruct|reasoning|preview|chat|vl|omni|hf|spot|fp[48]|\d{4}|\d{6}|\d{8}", re.I)
CHECK_EVERY = 86400                              # a list is asked for again after this long
RETRY_AFTER = 3600                               # ... or after a failed try
MAX_PER_USER = 24
_SKIP = re.compile(r"embed|moderation|ocr|voxtral|codestral|transcri|tts|audio|realtime|auto-review|vibe-cli", re.I)
_FAMILY = re.compile(r"claude-([a-z]+)-")


def _name(text: str, fallback: str) -> str:
    """A display name that fits the catalog's pattern."""
    cleaned = re.sub(r"[^\w .+-]", " ", str(text or "")).strip()[:40]
    return cleaned or fallback[:40]


def _known(provider: str) -> dict:
    return {m["id"]: m for m in catalog.SEED[provider]["models"]}


# Mistral (27.11.2026): its list names most models several times, as aliases that share the field "name"
# ("mistral-medium-2604", "mistral-medium-3-5" and "mistral-vibe-cli-with-tools" are all "mistral-medium-latest"), and
# its ids are no names for people. One id per model, a short name and how strong it is (strength): Mistral's models
# have no levels of their own, so the picker offers weak, middle, strong instead (catalog.by_strength).
_DATED = re.compile(r"-(\d{4})$")
_WORDS = {"mistral": "Mistral", "ministral": "Ministral", "glm": "GLM", "deepseek": "DeepSeek", "minimax": "MiniMax"}


def _mistral_usable(item: dict) -> bool:
    slug, caps = str(item.get("id") or ""), item.get("capabilities") or {}
    return bool(caps.get("completion_chat") and caps.get("function_calling") and not item.get("deprecation")
                and not slug.endswith("-latest") and not _SKIP.search(slug))


def _mistral_unique(raw: list, known: dict) -> list:
    """One item per model, in the order of the list: of the ids that share a "name", the starting list's (it knows
    the levels), else the one equal to the name, else one with a date (an exact version), else the first."""
    groups: dict[str, list] = {}
    for item in raw:
        if isinstance(item, dict) and _mistral_usable(item):
            groups.setdefault(str(item.get("name") or item.get("id")), []).append(item)

    def rank(key: str, item: dict) -> int:
        slug = str(item.get("id"))
        return 0 if slug in known else 1 if slug == key else 2 if _DATED.search(slug) else 3
    return [min(items, key=lambda item: rank(key, item)) for key, items in groups.items()]


def _short_name(slug: str) -> str:
    """'ministral-14b-2512' -> 'Ministral 14B', 'zai-glm-5-3' -> 'GLM 5.3', 'deepseek-v4-1-flash-1017' ->
    'DeepSeek V4.1 Flash', 'mistral-medium-3.5' -> 'Mistral Medium 3.5'."""
    words: list[str] = []
    numeric = False                       # the last word is a version: a number after it continues it ("5-3": 5.3)
    for part in _DATED.sub("", slug).removeprefix("zai-").split("-"):
        if not part:
            continue
        if re.fullmatch(r"\d+(\.\d+)?", part) and numeric:
            words[-1] += "." + part
        elif re.fullmatch(r"\d+b", part):
            words.append(part.upper())
            numeric = False
            continue
        elif re.fullmatch(r"v?\d+(\.\d+)?", part):
            words.append(part.upper())
        else:
            words.append(_WORDS.get(part, part.capitalize()))
            numeric = False
            continue
        numeric = True
    return _name(" ".join(words), slug)


_LIGHT = ("mini", "small", "flash", "lite", "nano", "tiny")   # a word that starts so: "ministral", "flash"
_HEAVY = ("large", "pro", "max", "ultra")


def strength(slug: str) -> str:
    """How strong a model is, as the catalog's hint: 'fast' (weak), 'balanced' (middle) or 'thorough' (strong).
    Only general marks in the id count, never a list of models (a new model sorts itself in, no
    upkeep): a size in billions first (up to 15B weak, from 70B strong), then words; nothing known is the middle."""
    words = re.split(r"[-_.]", slug.lower())
    for word in words:
        size = re.fullmatch(r"(\d+)b", word)
        if size:
            return "fast" if int(size.group(1)) <= 15 else "thorough" if int(size.group(1)) >= 70 else "balanced"
    if any(word.startswith(_LIGHT) for word in words):
        return "fast"
    if any(word.startswith(_HEAVY) for word in words):
        return "thorough"
    return "balanced"


def _distinct_names(entries: list) -> None:
    """Two models with the same short name ('Mistral Medium' of 2508 and of 2604): the dated one keeps its date."""
    names = [e["name"] for e in entries]
    for entry in entries:
        dated = _DATED.search(entry["id"])
        if names.count(entry["name"]) > 1 and dated:
            entry["name"] = _name(f"{entry['name']} {dated.group(1)}", entry["id"])


def normalize(provider: str, raw: list) -> list[dict]:
    """The models of one user's list in the catalog's form (catalog.parse), newest first, at most MAX_PER_USER."""
    if provider.startswith("custom-"):
        return _own_list(raw)
    known, found = _known(provider), []
    raw = raw if isinstance(raw, list) else []
    if provider == "mistral":
        raw = _mistral_unique(raw, known)
    for item in raw:
        if not isinstance(item, dict):
            continue
        if provider == "chatgpt":
            slug = str(item.get("slug") or item.get("id") or "")
            if item.get("visibility") not in (None, "list") or _SKIP.search(slug):
                continue
            levels = [lv.get("effort") if isinstance(lv, dict) else lv for lv in item.get("supported_reasoning_levels") or []]
            efforts = [e for e in levels if isinstance(e, str) and e != "ultra"] or ["medium"]
            default = item.get("default_reasoning_level") if item.get("default_reasoning_level") in efforts else efforts[0]
            images = "image" in (item.get("input_modalities") or [])
            entry = {"id": slug, "name": _name(item.get("display_name"), slug), "efforts": efforts,
                     "default_effort": default, "images": images}
        elif provider == "mistral":   # already usable and one per model (_mistral_unique)
            slug = str(item.get("id") or "")
            seed = known.get(slug, {})
            entry = {"id": slug, "name": seed.get("name") or _short_name(slug),
                     "efforts": seed.get("efforts", ["none"]), "default_effort": seed.get("default_effort", "none"),
                     "images": bool((item.get("capabilities") or {}).get("vision")), "hint": strength(slug)}
        else:   # claude: the family's short name (Claude Code takes "opus", "sonnet", ...): always its newest version
            match = _FAMILY.match(str(item.get("id") or ""))
            if not match:
                continue
            family = match.group(1)
            seed = known.get(family, {})
            entry = {"id": family, "name": seed.get("name", family.capitalize()), "efforts": seed.get("efforts", catalog._ALL),
                     "default_effort": seed.get("default_effort", "medium"), "images": True}
        seed = known.get(entry["id"], {})
        if seed.get("hint"):
            entry["hint"] = seed["hint"]
        if catalog._ID.fullmatch(entry["id"]) and entry["id"] not in {f["id"] for f in found}:
            found.append(entry)
    if provider == "mistral":
        _distinct_names(found)
    return found[:MAX_PER_USER]


def _merged(conn: sqlite3.Connection, provider: str) -> dict | None:
    """The provider's catalog from all users' lists (None while there is none): their models, the starting list's
    default and roles where those models are still there."""
    lists = [json.loads(r["models"]) for r in conn.execute(
        "SELECT models FROM ai_models WHERE provider = ? AND models != '[]' ORDER BY checked_at DESC", (provider,))]
    models, seen = [], set()
    for entries in lists:
        for entry in entries:
            if entry["id"] not in seen:
                seen.add(entry["id"])
                models.append(entry)
    if not models:
        return None
    seed = catalog.SEED[provider]
    data = {key: value for key, value in seed.items() if key not in ("models", "default_model")}
    data["models"] = models[:catalog.MAX_MODELS]
    ids = {m["id"] for m in data["models"]}
    data["default_model"] = seed["default_model"] if seed["default_model"] in ids else data["models"][0]["id"]
    data["roles"] = {r: pick for r, pick in (seed.get("roles") or {}).items() if pick[0] in ids}
    return data


def _own_entry(item: dict) -> dict | None:
    """One model of a further AI from its list (with what the runner found in the directory); None when it can not chat.
    `thinks` and `tools`: True, False or None (nobody says)."""
    slug = str(item.get("id") or "")
    outputs = item.get("output_modalities")
    if (not ai_link.REMOTE_MODEL.fullmatch(slug) or _NO_CHAT.search(slug) or item.get("model_type") in _NO_CHAT_TYPES
            or (isinstance(outputs, list) and outputs and "text" not in outputs)):
        return None

    def flag(key: str) -> bool | None:
        return item.get(key) if isinstance(item.get(key), bool) else None
    short = slug.split("/")[-1].split(":")[0]
    inputs = item.get("input_modalities")
    return {"id": slug, "name": _name(_short_name(short), short), "hint": strength(short),
            "thinks": flag("supports_thinking"), "tools": flag("supports_tools"),
            "context": item["context"] if isinstance(item.get("context"), int) and item["context"] > 0 else 0,
            "images": isinstance(inputs, list) and "image" in inputs, "released": str(item.get("release_date") or "")[:10],
            "offers": item["offers"] if isinstance(item.get("offers"), int) else 0,
            "special": bool(isinstance(outputs, list) and set(outputs) - {"text"})}


def _own_list(raw: list) -> list[dict]:
    """A further AI's list: chat models, those with tools and the strong ones first, at most OWN_MAX."""
    entries, seen = [], set()
    for item in raw if isinstance(raw, list) else []:
        entry = _own_entry(item) if isinstance(item, dict) else None
        if entry is not None and entry["id"] not in seen:
            seen.add(entry["id"])
            entries.append(entry)
    order = {"thorough": 0, "balanced": 1, "fast": 2}
    entries.sort(key=lambda e: (e["tools"] is not True, order.get(e["hint"], 1), e["thinks"] is not True))   # stable
    return entries[:OWN_MAX]


def own_id(slot: int, remote: str) -> str:
    return f"own-{slot}.{hashlib.sha256(remote.encode()).hexdigest()[:8]}"


def listed(conn: sqlite3.Connection, user_id: int, slot: int) -> list[dict]:
    """The stored list of the user's further AI in this place; [] while none is known."""
    row = conn.execute("SELECT models FROM ai_models WHERE user_id = ? AND provider = ?",
                       (user_id, f"custom-{slot}")).fetchone()
    return json.loads(row["models"]) if row else []


def standard_of(entries: list[dict]) -> str:
    """The model a connection starts with when the user named none: the first of the shortened list (strong ones
    come first there)."""
    chosen = shortened(entries)
    return next((e["id"] for e in entries if e["id"] in chosen), entries[0]["id"] if entries else "")


def _maker(slug: str) -> str:
    return slug.split("/")[0].lower() if "/" in slug else re.split(r"[-_.:]", slug.lower())[0]


def shortened(entries: list[dict], keep: str = "") -> set[str]:
    """The ids a shortened list shows: per strength at most PER_STRENGTH. `keep` (the connection's standard) is in and
    counts. Models with tools first, the others only fill free places; among them one per maker before a second one;
    then who thinks, who is common (COMMON), who sees pictures, who is newer. Size alone decides nothing. A second
    offer of a model already chosen (another size, date or ":free") is left out; special models (translators,
    generators of pictures or sound) never get in."""
    out: set[str] = set()
    taken: set[str] = set()
    for hint in catalog.STRENGTHS:
        group = [e for e in entries if e.get("hint") == hint]
        chosen = [e for e in group if e["id"] == keep]
        taken |= {_model_of(e["id"]) for e in chosen}
        candidates = [e for e in group if e["id"] != keep and not e.get("special") and not _SPECIAL.search(e["id"])]
        candidates.sort(key=lambda e: e.get("released") or "", reverse=True)   # newest first, kept by the stable sort
        candidates.sort(key=lambda e: ":" in e["id"])                          # the plain offer before ":free" and such
        candidates.sort(key=lambda e: (e.get("thinks") is not True, -min(e.get("offers") or 0, COMMON),
                                       not e.get("images")))
        for with_tools in (True, False):
            pool = [e for e in candidates if (e.get("tools") is True) == with_tools]
            while len(chosen) < PER_STRENGTH:
                pool = [e for e in pool if _model_of(e["id"]) not in taken]
                if not pool:
                    break
                makers = {_maker(e["id"]) for e in chosen}
                pick = next((e for e in pool if _maker(e["id"]) not in makers), pool[0])
                chosen.append(pick)
                taken.add(_model_of(pick["id"]))
        out |= {e["id"] for e in chosen}
    return out


def _words(slug: str, sizes: bool) -> str:
    """The words of an id that name a model to a person."""
    return "-".join(w for w in re.split(r"[-_]", slug.split("/")[-1].split(":")[0])
                    if w and not _FILLER.fullmatch(w) and (sizes or not _SIZE.fullmatch(w)))


def _model_of(slug: str) -> str:
    return _words(slug, False).lower()


def short_names(ids: list[str]) -> dict[str, str]:
    """{id: family, version and variant}. Where two would then read the same, the size stays in the name; where even
    that is the same, the whole last part of the id."""
    def parts(slug: str, sizes: bool) -> str:
        return _name(_short_name(_words(slug, sizes)), slug.split("/")[-1])
    out = {i: parts(i, False) for i in ids}
    for again in (lambda i: parts(i, True), lambda i: i.split("/")[-1][-40:]):
        counts = Counter(out.values())
        out = {i: again(i) if counts[name] > 1 else name for i, name in out.items()}
    return out


def lists_full(conn: sqlite3.Connection, user_id: int) -> bool:
    """The user switched the shortening of model lists off."""
    row = conn.execute("SELECT value FROM agent_settings WHERE user_id = ? AND key = ?", (user_id, LISTS)).fetchone()
    return bool(row and row["value"] == "full")


def set_lists(user_id: int, full: bool) -> None:
    with db.connect() as conn:
        conn.execute("INSERT INTO agent_settings (user_id, key, value) VALUES (?, ?, ?)"
                     " ON CONFLICT(user_id, key) DO UPDATE SET value = excluded.value",
                     (user_id, LISTS, "full" if full else "short"))


def unlisted(conn: sqlite3.Connection, user_id: int) -> set[str]:
    """Models of the AIs chosen by strength (catalog.by_strength) that a shortened list leaves out."""
    if lists_full(conn, user_id):
        return set()
    out: set[str] = set()
    for provider in catalog.PROVIDERS:
        if not catalog.by_strength(provider):
            continue
        ids = allowed(conn, user_id, provider)
        found = [m for m in catalog.provider(provider).models if ids is None or m.id in ids]
        for strength_ in catalog.STRENGTHS:
            group = sorted((m for m in found if catalog.strength_of(m) == strength_), key=lambda m: not m.images)
            out |= {m.id for m in group[PER_STRENGTH:]}
    return out


@dataclass(frozen=True)
class OwnModel:
    id: str          # own-N or own-N.<hash>
    slot: int
    name: str        # the model's short name ("": no list, the connection's name stands for it)
    label: str       # the connection's name
    hint: str | None
    thinks: bool | None
    tools: bool | None
    top: bool = True   # in the shortened list (always, when the user wants the full one)

    @property
    def full(self) -> str:
        return f"{self.label} · {self.name}" if self.name else self.label


def own_models(conn: sqlite3.Connection, user_id: int) -> list[OwnModel]:
    """Every model the user can choose at his connected further AIs: per connection its standard ("own-N"), then the
    others of its list."""
    out, full = [], lists_full(conn, user_id)
    for row in ai_link.custom_rows(conn, user_id):
        slot = row["slot"]
        if not ai_link.connected_in(conn, user_id, row["name"]):
            continue
        entries = listed(conn, user_id, slot)
        first = next((e for e in entries if e["id"] == row["model"]), None)
        ids = [e["id"] for e in entries] + ([] if first or not entries else [row["model"]])
        top = {e["id"] for e in entries} if full else shortened(entries, row["model"])
        names = {i: i for i in ids} if full else short_names(ids)
        if not full:   # what is shown only has to differ from what else is shown
            names.update(short_names([i for i in ids if i in top]))
        out.append(OwnModel(f"own-{slot}", slot, names[row["model"]] if entries else "", row["label"],
                            first["hint"] if first else None, first["thinks"] if first else None,
                            first["tools"] if first else None))
        out += [OwnModel(own_id(slot, e["id"]), slot, names[e["id"]], row["label"], e["hint"], e["thinks"],
                         e["tools"], e["id"] in top) for e in entries if e["id"] != row["model"]]
    return out


def toolless(conn: sqlite3.Connection, user_id: int) -> set[str]:
    """The user's models known to have no tools: fine for the manager chat, never for a role's run."""
    return {m.id for m in own_models(conn, user_id) if m.tools is False}


def saw_thinking(conn: sqlite3.Connection, user_id: int, model: str) -> None:
    """An answer of this model came with thoughts: where nobody said whether it thinks, it does."""
    match = catalog.OWN_MODEL.fullmatch(model or "")
    if not match:
        return
    slot = int(match.group(1)[4:])
    entries = listed(conn, user_id, slot)
    row = conn.execute("SELECT remote_model FROM ai_connections WHERE user_id = ? AND provider = ?",
                       (user_id, f"custom-{slot}")).fetchone()
    for entry in entries:
        here = own_id(slot, entry["id"]) == model if match.group(2) else bool(row) and entry["id"] == row["remote_model"]
        if here and entry["thinks"] is None:
            entry["thinks"] = True
            conn.execute("UPDATE ai_models SET models = ? WHERE user_id = ? AND provider = ?",
                         (json.dumps(entries), user_id, f"custom-{slot}"))


def _save_own(conn: sqlite3.Connection, user_id: int, provider: str, entries: list) -> None:
    """Before a connection's new list is kept: what was seen (thinking) stays; a standard model that was in the list and
    left it is replaced."""
    before = {e["id"]: e for e in listed(conn, user_id, int(provider.split("-")[1]))}
    for entry in entries:
        if entry["thinks"] is None:
            entry["thinks"] = before.get(entry["id"], {}).get("thinks")
    row = conn.execute("SELECT remote_model FROM ai_connections WHERE user_id = ? AND provider = ?",
                       (user_id, provider)).fetchone()
    if row and row["remote_model"] in before and row["remote_model"] not in {e["id"] for e in entries}:
        conn.execute("UPDATE ai_connections SET remote_model = ? WHERE user_id = ? AND provider = ?",
                     (standard_of(entries), user_id, provider))


def save(user_id: int, provider: str, raw: list | None, now: int | None = None) -> bool:
    """Runner: the user's list (None: the AI could not be asked). The catalog of the provider follows. False if the
    list could not be used (nothing changes then but the time of the try)."""
    own = provider in ai_link.SLOTS
    if provider not in FETCHABLE and not own:
        raise ValueError("provider")
    now = int(now if now is not None else time.time())
    entries = normalize(provider, raw) if raw is not None else None
    with db.connect() as conn:
        if entries and own:
            _save_own(conn, user_id, provider, entries)
        if entries:
            conn.execute("INSERT INTO ai_models (user_id, provider, models, checked_at, tried_at) VALUES (?, ?, ?, ?, ?)"
                         " ON CONFLICT(user_id, provider) DO UPDATE SET models = excluded.models,"
                         " checked_at = excluded.checked_at, tried_at = excluded.tried_at",
                         (user_id, provider, json.dumps(entries), now, now))
        else:
            conn.execute("INSERT INTO ai_models (user_id, provider, models, checked_at, tried_at) VALUES (?, ?, '[]', 0, ?)"
                         " ON CONFLICT(user_id, provider) DO UPDATE SET tried_at = excluded.tried_at",
                         (user_id, provider, now))
        data = _merged(conn, provider) if entries and not own else None
    if own:
        return bool(entries)
    if data is None:
        return False
    try:
        catalog.store(provider, data)
    except ValueError:
        return False
    return True


def due(now: int | None = None) -> list[dict]:
    """Runner: the users' AIs whose list is to be asked for (connected; never asked, a day old, or a failed try an
    hour ago)."""
    now = int(now if now is not None else time.time())
    out = []
    with db.connect() as conn:
        users_ = [r["id"] for r in conn.execute("SELECT id FROM users WHERE deleted_at IS NULL ORDER BY id")]
        for user_id in users_:
            ais = [{"provider": p} for p in aichoice.connected_list(conn, user_id) if p in FETCHABLE]
            for place in ai_link.custom_rows(conn, user_id):   # the runner needs the address and whether it is allowed
                if ai_link.connected_in(conn, user_id, place["name"]):
                    ais.append({"provider": place["name"], "endpoint": place["endpoint"],
                                "lan": netaddresses.allows(conn, user_id, place["endpoint"])})
            for ai in ais:
                row = conn.execute("SELECT checked_at, tried_at, models FROM ai_models WHERE user_id = ? AND provider = ?",
                                   (user_id, ai["provider"])).fetchone()
                old = (row is not None and ai["provider"] in ai_link.SLOTS   # kept before a field was added
                       and row["models"] != "[]" and '"offers"' not in row["models"])
                if row is None or ((old or now - row["checked_at"] > CHECK_EVERY)
                                   and now - row["tried_at"] > RETRY_AFTER):
                    out.append({"user_id": user_id, **ai})
    return out


def allowed(conn: sqlite3.Connection, user_id: int, provider: str) -> set[str] | None:
    """The model ids the user's AI offered him, or None while his list is not known (then every model counts). For his
    further AIs: the stand-ins of the places he connected."""
    if provider == "custom":
        return ({f"own-{n}" for n in ai_link.custom_connected(conn, user_id)}
                | {m.id for m in own_models(conn, user_id)})
    row = conn.execute("SELECT models FROM ai_models WHERE user_id = ? AND provider = ? AND models != '[]'",
                       (user_id, provider)).fetchone()
    return None if row is None else {m["id"] for m in json.loads(row["models"])}


def permits(conn: sqlite3.Connection, user_id: int, model: str) -> bool:
    """May this user choose this model (it is in his list, or his list is not known yet)?"""
    ids = allowed(conn, user_id, catalog.provider_of(model))
    return ids is None or model in ids

