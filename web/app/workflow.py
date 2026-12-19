"""The chain of the agents as a pure state machine: no database, no HTTP (KONZEPT-AGENTEN.md 10).

A task walks through stages; every stage but merging belongs to one role:

    coding (programmer) -> [the project's tests, run by the hub] -> testing (tester) -> reviewing (reviewer)
        -> merging (the runner brings the branch into main) -> documenting (chef, the manager) -> done

A failed test, a failing tester or an objection of the reviewer sends the task back to coding (`returns` + 1); after a
return the whole chain runs again. There is no approval by the user: the reviewer's ok merges. A task can stand still
without leaving its stage (`hold`): "question" (a role waits for an answer of the manager or the user), "todo" (a role
waits for something only the user can do, in "For you") and "decision" (the user decides how it goes on: again, accept
as it is, or cancel). Every role is always on (no switch for tester and reviewer). Ends: done,
cancelled.
"""
from dataclasses import dataclass

ROLES = ("chef", "programmer", "tester", "reviewer")
STAGES = ("coding", "testing", "reviewing", "merging", "documenting")   # a task on its way
ENDS = ("done", "cancelled")
STAGE_ROLE = {"coding": "programmer", "testing": "tester", "reviewing": "reviewer", "documenting": "chef"}
RESULTS = {
    "programmer": ("done", "question", "blocked", "failed"),
    "tester": ("pass", "fail", "not_testable", "question", "blocked", "failed"),
    "reviewer": ("ok", "objections", "question", "blocked", "failed"),
    "chef": ("done", "failed"),
}
HOLDS = ("question", "todo", "decision")
CHOICES = ("again", "accept", "cancel")          # the user's answers to a decision
# Why a task waits for a decision (the hub's facts; the manager explains them in plain words, prompts.explain):
WHY = ("returns",   # sent back MAX_RETURNS times
       "stuck",     # the programmer was sent back and changed nothing
       "failed",    # a run failed or stopped twice in a row
       "nothing",   # the programmer says done but the task changed nothing
       "asks",      # the roles asked more than MAX_ASKS questions that hold the task
       "format",    # a role's answer had no valid result, also when asked again
       "merge",     # the finished change could not be taken into main
       "budget",    # the task used its token budget (budget.py)
       "loop",      # the runner ended a run that went round in circles (same call again and again, nothing new)
       "tests",     # the project's tests stood still or ran past the longest time (not red: the code may be right)
       "old")       # a task from before the rebuild (22.11.2026, db.py)
MAX_RETURNS = 3
LOOKS_ONLY = (".css", ".html", ".md", ".txt", ".svg")   # files that carry no logic
LOOKS_MAX = 80                                          # changed lines up to which such a change goes without the AI tester


def looks_only(diff: str) -> bool:
    """Whether a change (git diff text) touches only files without logic (LOOKS_ONLY) and at most LOOKS_MAX lines: the
    hub's tests and the programmer's own look at the result are enough, an AI tester would only repeat them."""
    files = [line.split(" b/", 1)[-1].strip() for line in diff.splitlines() if line.startswith("diff --git ")]
    lines = sum(1 for line in diff.splitlines() if line[:1] in "+-" and line[:3] not in ("+++", "---"))
    return bool(files) and not diff.rstrip().endswith("[... cut]") and all(f.lower().endswith(LOOKS_ONLY) for f in files) and lines <= LOOKS_MAX
MAX_ASKS = 3


@dataclass(frozen=True)
class Step:
    stage: str              # a stage or an end
    hold: str = ""          # "" or one of HOLDS
    returns: int = 0
    manual_check: bool = False   # somebody has to check it by hand (not testable, accepted as it is)
    why: str = ""           # one of WHY when hold is "decision"


def forward(stage: str, returns: int, manual_check: bool) -> Step:
    """The stage after `stage` went well; after documenting the task is done."""
    index = STAGES.index(stage) + 1
    return Step(STAGES[index] if index < len(STAGES) else "done", "", returns, manual_check)


def back(returns: int, manual_check: bool) -> Step:
    """Back to the programmer; after MAX_RETURNS returns the user decides (the task still waits at coding)."""
    if returns + 1 > MAX_RETURNS:
        return Step("coding", "decision", returns, manual_check, "returns")
    return Step("coding", "", returns + 1, manual_check)


def decision(stage: str, returns: int, manual_check: bool, why: str) -> Step:
    if why not in WHY:
        raise ValueError("Unbekannter Grund")
    return Step(stage, "decision", returns, manual_check, why)


def after_run(stage: str, result: str, returns: int, manual_check: bool, *,
              tests: bool | None = None, changed: bool = True, stuck: bool = False, on_device: bool = False,
              looks_only: bool = False) -> Step:
    """The role of `stage` reported `result` (already a valid one, RESULTS). Where does the task go?

    `tests` (programmer only): the project's tests the hub ran after him, True passed, False failed, None none.
    `changed`: the task changed something against main. `stuck`: the programmer was sent back and committed nothing.
    `looks_only`: the change is small and without logic (looks_only()): with green tests it skips the AI tester.
    `on_device`: the hub's device protocol shows the programmer changed something on a device of the project. Work only
    on a device has no diff for tester and reviewer: it is done, to be checked by hand.
    A failed run reaches this only when it failed twice (agents.py tries once more first)."""
    role = STAGE_ROLE.get(stage)
    if role is None:
        raise ValueError("Stufe hat keinen Agenten")
    if result not in RESULTS[role]:
        raise ValueError("Ergebnis passt nicht zur Rolle")
    if stage == "documenting":            # the change is merged already: a failed note does not undo it
        return Step("done", "", returns, manual_check)
    if result == "question":
        return Step(stage, "question", returns, manual_check)
    if result == "blocked":
        return Step(stage, "todo", returns, manual_check)
    if result == "failed":
        return decision(stage, returns, manual_check, "failed")
    if stage == "coding":
        if stuck:
            return decision(stage, returns, manual_check, "stuck")
        if not changed and on_device:
            return Step("done", "", returns, True)
        if not changed:
            return decision(stage, returns, manual_check, "nothing")
        if tests is False:
            return back(returns, manual_check)
        if tests and looks_only:
            return Step("reviewing", "", returns, manual_check)
        return forward(stage, returns, manual_check)
    if stage == "testing":
        if result == "fail":
            return back(returns, manual_check)
        return forward(stage, returns, manual_check or result == "not_testable")
    if result == "objections":            # reviewing
        return back(returns, manual_check)
    return forward(stage, returns, manual_check)


def after_merge(ok: bool, returns: int, manual_check: bool) -> Step:
    """The runner merged the branch into main (on to the documentation), or the server could not do it: then the user
    decides ("again" tries the same step once more)."""
    if ok:
        return forward("merging", returns, manual_check)
    return decision("merging", returns, manual_check, "merge")


def can_accept(changed: bool, why: str) -> bool:
    """Whether "accept as it is" fits a task that waits for a decision: only when there is work to take, or when the
    programmer reported done and the task needed no change ("nothing"). A failed or stopped run without a change is never
    done (run report 18.12.2026: tasks showed done while the programmer had failed)."""
    return changed or why == "nothing"


def after_decision(choice: str, stage: str, returns: int, manual_check: bool, changed: bool, why: str = "") -> Step:
    """The user's decision on a task that waits for one. again: the stage where it stands runs once more, with a fresh
    count of returns; accept: the work as it is goes into main (to be checked by hand), only where `can_accept`;
    cancel: it is dropped."""
    if choice == "again":
        return Step(stage, "", 0, manual_check)
    if choice == "accept":
        if not can_accept(changed, why):
            raise ValueError("Nichts zu übernehmen")
        return Step("merging" if changed else "done", "", returns, True)
    if choice == "cancel":
        return Step("cancelled", "", returns, manual_check)
    raise ValueError("Unbekannte Entscheidung")
