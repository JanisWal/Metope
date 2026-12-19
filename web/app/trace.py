"""The run report of a project: its recent manager chats and agent runs as one JSON file the user can hand on to find
out where a run loses time or tokens. Only the user's own project; keys, tokens, passwords, mail and IP addresses are
taken out of every text (`scrub`), and long texts are cut.
"""
import re
import time

from . import ai_link, db, events, failures, models, updates, workflow

LIMIT = 50          # chats and runs each, newest first
TEXT_MAX = 8000     # characters of one text field

_SECRETS = [
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(-----END [A-Z ]*PRIVATE KEY-----|\Z)", re.S), "[removed: key]"),
    (re.compile(r"AGE-SECRET-KEY-1[0-9A-Z]+"), "[removed: key]"),
    (re.compile(r"\b(?:sk-[\w-]{16,}|gh[pousr]_\w{20,}|github_pat_\w{20,}|AKIA[0-9A-Z]{16}|xox[abprs]-[\w-]{10,}"
                r"|hubdev-[\w-]+|re_\w{16,}|eyJ[\w-]{10,}\.[\w-]{10,}\.[\w-]+)"), "[removed: secret]"),
    (re.compile(r"(?i)\b(bearer\s+|(?:token|password|passwort|kennwort|secret|api[_-]?key|passphrase)\s*[:=]\s*[\"']?)"
                r"(?!\[removed)[^\s\"',]+"), r"\1[removed]"),
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[mail]"),
    (re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"), "[ip]"),
    (re.compile(r"\b[A-Za-z0-9+_=-]{40,}"), "[removed: long value]"),
]


def scrub(text: str | None, limit: int = TEXT_MAX) -> str:
    """The text without anything that looks like a secret or an address, at most `limit` characters."""
    text = text or ""
    for pattern, replacement in _SECRETS:
        text = pattern.sub(replacement, text)
    return text if len(text) <= limit else text[:limit] + f" [... cut, {len(text) - limit} more characters]"


def _usage(conn, user_id: int, project_id: int, kind_run: bool, ref: int) -> list[dict]:
    rows = conn.execute(
        "SELECT provider, model, credential, kind, role, purpose, tokens_in, tokens_out, cache_read, cache_write, seconds,"
        " partial FROM ai_usage WHERE user_id = ? AND project_id = ? AND ref = ? AND (kind = 'run') = ? ORDER BY id",
        (user_id, project_id, ref, kind_run)).fetchall()
    return [dict(r) for r in rows]


def _chats(conn, user_id: int, project_id: int) -> list[dict]:
    rows = conn.execute(
        "SELECT * FROM chat_messages WHERE user_id = ? AND project_id = ? ORDER BY id DESC LIMIT ?",
        (user_id, project_id, LIMIT)).fetchall()
    out = []
    for r in rows:
        out.append({
            "id": r["id"], "kind": r["kind"], "status": r["status"], "provider": r["provider"], "model": r["model"],
            "effort": r["effort"], "mode": r["mode"], "credential": r["credential"], "tried": r["tried"],
            "asked_at": r["created_at"], "wait_seconds": (r["started_at"] - r["created_at"]) if r["started_at"] else None,
            "rounds": r["rounds"], "extra_chars": len(r["extra"] or ""), "memory_saved": bool(r["memory_saved"]),
            "failure": failures.kind(r["answer"]) if r["status"] == "failed" else "",
            "question": scrub(r["prompt"]), "answer": scrub(r["answer"]), "thoughts": scrub(r["thoughts"]),
            "usage": _usage(conn, user_id, project_id, False, r["id"]),
        })
    return out


def _runs(conn, user_id: int, project_id: int) -> tuple[list[dict], list[dict]]:
    rows = conn.execute(
        "SELECT r.*, t.title AS task_title FROM agent_runs r JOIN agent_tasks t ON t.id = r.task_id"
        " WHERE t.project_id = ? ORDER BY r.id DESC LIMIT ?", (project_id, LIMIT)).fetchall()
    runs = [{
        "id": r["id"], "task": r["task_id"], "task_title": scrub(r["task_title"], 300), "role": r["role"],
        "purpose": r["purpose"], "provider": r["provider"], "model": r["model"], "effort": r["effort"],
        "credential": r["credential"], "tried": r["tried"], "status": r["status"], "result": r["result"],
        "queued_at": r["created_at"], "started_at": r["started_at"], "finished_at": r["finished_at"],
        "seconds": r["seconds"], "tokens_in": r["tokens_in"], "tokens_out": r["tokens_out"],
        "failure": failures.kind(r["report"]) if r["result"] == "failed" else "",
        "report": scrub(r["report"]), "thoughts": scrub(r["thoughts"]),
        "usage": _usage(conn, user_id, project_id, True, r["id"]),
    } for r in rows]
    ids = sorted({r["task"] for r in runs})
    tasks = [{
        "id": t["id"], "title": scrub(t["title"], 300), "kind": t["kind"], "stage": t["stage"], "hold": t["hold"],
        "hold_why": t["hold_why"], "returns": t["returns"], "asks": t["asks"], "retried": t["retried"],
        "manual_check": bool(t["manual_check"]), "diff_stat": scrub(t["diff_stat"], 2000), "tests_exit": t["tests_exit"],
        "created_at": t["created_at"], "finished_at": t["finished_at"],
    } for t in conn.execute(f"SELECT * FROM agent_tasks WHERE project_id = ? AND id IN ({','.join('?' * len(ids))})",
                            (project_id, *ids)).fetchall()] if ids else []
    return runs, tasks


# a run that answered as its role is asked to (workflow.RESULTS), whatever it found
GOOD_RUN = {r for results in workflow.RESULTS.values() for r in results if r != "failed"}


def _names(conn, user_id: int) -> dict[str, str]:
    """The real name behind a further AI's model id ("own-1" -> "Nvidia · kimi-k2"), as the user named it."""
    names = {f"own-{r['slot']}": f"{r['label']} · {r['model']}" for r in ai_link.custom_rows(conn, user_id)}
    names.update({m.id: m.full for m in models.own_models(conn, user_id) if m.id not in names})
    return names


def per_ai(entries: list[dict], names: dict[str, str]) -> list[dict]:
    """How every AI and model did in these events, attempt by attempt (a run handed on counts at each AI it reached):
    answers and good answers, failures by kind, tokens, and input tokens per good answer. Most used first."""
    out: dict[str, dict] = {}
    for e in entries:
        if e.get("kind") not in ("run_end", "chat_answer") or not e.get("ai"):
            continue
        model = str(e.get("model") or "")
        one = out.setdefault(f"{e['ai']}/{model}", {
            "ai": e["ai"], "model": model, "name": names.get(model, model), "answers": 0, "good": 0, "failed": {},
            "tokens_in": 0, "tokens_out": 0, "cached": 0})
        one["answers"] += 1
        good = bool(e.get("ok")) and not e.get("failure") if e["kind"] == "chat_answer" else e.get("result") in GOOD_RUN
        one["good"] += good
        if not good:
            why = e.get("failure") or str(e.get("result") or "other")
            one["failed"][why] = one["failed"].get(why, 0) + 1
        for key in ("tokens_in", "tokens_out", "cached"):
            one[key] += int(e.get(key) or 0)
    for one in out.values():
        one["success_rate"] = round(one["good"] / one["answers"], 2)
        one["tokens_in_per_good"] = one["tokens_in"] // one["good"] if one["good"] else None
    return sorted(out.values(), key=lambda one: -one["answers"])


def report(user_id: int, project_id: int, now: int | None = None) -> dict | None:
    """The report of the user's project, or None if it is not theirs. Times are Unix seconds."""
    with db.connect() as conn:
        if not db.owns_project(conn, user_id, project_id):
            return None
        runs, tasks = _runs(conn, user_id, project_id)
        entries = events.of_project(conn, project_id)
        return {"format": "run-report-1", "made_at": int(now if now is not None else time.time()),
                "hub": updates.installed() or {}, "limits": {"per_list": LIMIT, "text_max": TEXT_MAX},
                "per_ai": per_ai(entries, _names(conn, user_id)),
                "chats": _chats(conn, user_id, project_id), "runs": runs, "tasks": tasks, "events": entries}
