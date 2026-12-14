"""What happened in a project, step by step, for finding where work loses time or tokens or takes a wrong turn.

The hub writes its own facts at the places that decide: a task's stage, a run's start and end, a switch of the AI, a
board item, a command on a device. The facts are fixed words and numbers only; every hub keeps them and the run report
(trace.py) carries them. No free text is kept. The newest KEEP entries of a project stay; they go with the project. Standard library only.
"""
import json
import os
import sqlite3
import time

KEEP = 5000        # entries of one project
TRIM_EVERY = 100   # the old ones are cut after every so many new entries
WORD = 60          # a word is cut to this length


def note(conn: sqlite3.Connection, project_id: int, kind: str, task_id: int | None = None, now: int | None = None,
         text: str = "", **facts) -> None:
    """Write one entry inside the caller's transaction. `facts`: numbers, booleans and fixed words of the hub. `text`
    is the text behind the entry; it is not stored here."""
    kept = {k: v[:WORD] if isinstance(v, str) else v for k, v in facts.items() if v is not None and v != ""}
    at = int(now if now is not None else time.time())
    entry = conn.execute(
        "INSERT INTO events (project_id, task_id, at, kind, facts, text) VALUES (?, ?, ?, ?, ?, ?)",
        (project_id, task_id, at, kind, json.dumps(kept, separators=(",", ":")), "")).lastrowid
    if entry % TRIM_EVERY == 0:
        conn.execute("DELETE FROM events WHERE project_id = ? AND id <= (SELECT id FROM events WHERE project_id = ?"
                     " ORDER BY id DESC LIMIT 1 OFFSET ?)", (project_id, project_id, KEEP))


def of_project(conn: sqlite3.Connection, project_id: int) -> list[dict]:
    """The entries of a project, oldest first (the caller knows the project is the user's)."""
    rows = conn.execute("SELECT task_id, at, kind, facts FROM events WHERE project_id = ? ORDER BY id DESC LIMIT ?",
                        (project_id, KEEP)).fetchall()[::-1]
    return [{"at": r["at"], "kind": r["kind"], "task": r["task_id"], **json.loads(r["facts"])} for r in rows]
