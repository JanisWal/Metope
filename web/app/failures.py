"""Why an AI's answer or run failed, in one place for the manager chat and the agent runs ("You've hit
your 5-hour limit" was not seen as a used-up quota, so neither the API key nor the next AI took over). Standard library.

Kinds: "server" (our own fault: a saved credential the server can not read; nothing is deleted), "plan" (the account's
plan does not include the program, e.g. ChatGPT without Codex), "auth" (sign-in lost or key refused), "limit" (quota,
rate or credit used up), "unavailable" (the AI's service is down or overloaded for a while: 5xx, not reachable; the
program already tried a few times), "unusable" (an answer came back but held nothing to use: empty, machine text the
hub does not read, or it only announced its work; after it was asked once more; reply.unusable), "timeout", "steps" (the step limit of the hub's loop), "other".
The patterns come from the programs' real messages (Claude Code, Codex, Mistral Vibe, OpenAI-format APIs); a new
wording gets a line in `LIMIT` or `AUTH` and a case in tests/test_failures.py.
"""
import re

SERVER = re.compile(r"^Server: the saved credential")
PLAN = re.compile(r"\(plan\)")
AUTH = re.compile(r"authenticat|not logged in|/login|oauth token has expired|invalid (x-)?api.?key|incorrect api key"
                  r"|\b401\b|unauthori[sz]ed|token_expired|refresh token|token could not be refreshed"
                  r"|log out and sign in again|auth\.openai\.com/oauth/token", re.I)
LIMIT = re.compile(r"usage.?limit|limit reached|hit your [\w -]{0,24}limit|(5-hour|weekly|daily|monthly) limit"
                   r"|rate.?limit|\b429\b|too many requests|no credit|credit balance|out of (extra )?usage|quota"
                   r"|· ?resets|resets at \d|try again in \d", re.I)
# 5xx of the AI's service or no connection to it, as the programs say it (run report 18.12.2026: "HTTP 503 ... no
# JetStream ack", "not reachable: TimeoutError"); bound to their wording, so a role's report about its own work never
# matches. A refusal of the request itself (4xx) is not in it.
UNAVAILABLE = re.compile(r"stopped \(refused\): (HTTP 5\d\d|not reachable)|API Error:? 5\d\d|overloaded_error", re.I)
UNUSABLE = "Unusable answer"                   # the hub's own reason for it (reply.unusable), then the kind in brackets
SWITCH = ("auth", "limit", "server", "plan", "unavailable", "unusable")   # kinds after which the user's next AI takes over
EXHAUSTED = ("auth", "limit")                  # kinds after which the plan gives way to the user's API key
REST = ("limit", "unavailable")                # kinds after which the AI rests a while (aichoice.rest)
WAIT = ("auth", "limit", "unavailable")        # kinds after which a run waits for an AI instead of failing its task


def unusable(why: str) -> str:
    """The reason to store for an answer that can not be used (reply.unusable gives `why`)."""
    return f"{UNUSABLE} ({why})"


def kind(reason: str) -> str:
    """The kind of a failed answer or run (see the module text)."""
    reason = reason or ""
    if reason.startswith(UNUSABLE):
        return "unusable"
    if SERVER.search(reason):
        return "server"
    if PLAN.search(reason):
        return "plan"
    if AUTH.search(reason):
        return "auth"
    if LIMIT.search(reason):
        return "limit"
    if UNAVAILABLE.search(reason):
        return "unavailable"
    if reason.lower().startswith("timeout"):
        return "timeout"
    if reason.startswith("Too many steps"):
        return "steps"
    return "other"
