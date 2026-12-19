"""The tool loop for an AI that has only an API, no program of its own (every AI must be usable).
Standard library only; runs inside the run's container (image metope-agent) as the run user, like Claude Code or
Mistral Vibe would.

Any API that speaks the OpenAI chat format (`POST /v1/chat/completions`: OpenRouter, Groq, DeepSeek, a local Ollama or
LM Studio, ...) works. The loop sends the package (stdin) to the model, runs the tools the model asks for (hub_tools.py)
and sends the results back, until the model answers without a tool call, or the steps or the time run out.
- Tool calls the API's own way ("tools", "tool_calls") when the model can; if the API refuses that (400), the same
  tools in plain text: <tool name="NAME">{"arg": "value"}</tool>, the result comes back as <tool-result>. A weaker model
  that can do neither still answers; it just has no tools.
- Every request goes to the egress gateway (HUB_GATEWAY, port 3132) with the run's ticket; the gateway knows the real
  address and key of the user's AI (runner/tokens.py, runner/egress.py). The run never sees either.

Environment (checked values only, launcher.build_hubloop_command): HUB_GATEWAY, HUB_KEY (the ticket), HUB_MODEL (the
model name at the user's AI), HUB_JOB (chat-all, chat-apart, chat-brief, chat-sort, run, run-brief), HUB_TURNS, HUB_SECONDS,
HUB_IMAGES. Output like runner/vibe_entry.py: lines {"thought": ...} while it runs, then ONE
last line {"ok", "text", "tokens_in", "tokens_out", "outcome", "error"}.
"""
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hub_tools  # noqa: E402  (next to this file in the image)

# The tools per job; the rest of the job's limits come from the launcher (turns, seconds, proxy).
JOB_TOOLS = {
    "chat-all": ("look", "list_files", "read_file", "grep", "run", "fetch"),
    "chat-apart": ("look", "list_files", "read_file", "grep", "run"),
    "chat-brief": (),
    "chat-sort": ("look", "list_files", "read_file", "grep"),
    "run": ("look", "list_files", "read_file", "grep", "write_file", "edit_file", "run", "fetch"),
    "run-brief": (),
}
MAX_RESULT = 30000            # characters of one tool result that go back to the model
REQUEST_SECONDS = 240         # the longest wait for an answer, or between two pieces of a streamed one
# Answers come in pieces (stream), with the usage in the last one: a slow model that is still writing is not dead.
STREAM = {"stream": True, "stream_options": {"include_usage": True}}
# The whole conversation goes to the API with every step, so old tool results are paid for again and again (run report
# 18.12.2026: 1.4 to 3.9 million input tokens for a few thousand output tokens). Only the newest KEEP_RESULTS results go
# back whole; older ones shrink to their first OLD_RESULT characters (the model can call the tool again).
KEEP_RESULTS = 6
OLD_RESULT = 400
# With a known context window (HUB_CONTEXT, tokens) the conversation is kept under this share of it, counted at
# CHARS_PER_TOKEN characters per token (a cautious mean for code and prose): room for the answer, and no "too long".
CONTEXT_SHARE = 0.6
CHARS_PER_TOKEN = 3
SHORTENED = "\n[older result shortened by the hub; call the tool again if you need it]"
# A busy or briefly unreachable API (5xx, no connection, time out) or one that says "too often" (429: free plans count
# requests per minute) is asked again after these pauses, within the run's time; another refusal of the request is not
# (run report 18.12.2026: HTTP 503 "no JetStream ack", TimeoutError).
RETRY_PAUSES = (10, 30, 90)
# A chat answer that used all its steps but one is asked for its answer, without tools, instead of ending with none.
LAST_STEP = ("[hub] Your steps are used up, no tool can be called any more. Give the user your final answer now, from what "
             "you know so far, in the form the first message asks for, and say what is still open.")
TRANSIENT = (0, 429, 500, 502, 503, 504, 529)
# A model that used its output for thoughts only and gave no answer is asked for it once more.
NO_ANSWER = "[hub] Your last reply held no answer. Give your answer now, in the form the first message asks for."
_TEXT_TOOL = re.compile(r"<tool\s+name=\"([a-z_]{1,20})\">(.*?)</tool>", re.S)
TEXT_RULE = (
    "Tools: you can use these tools. To use one, answer with only <tool name=\"NAME\">{JSON arguments}</tool> (one or "
    "more); the result comes back in <tool-result>. When you have the answer, write it without any <tool>.\n")


class Stop(Exception):
    """The API refused (with the reason) or could not be reached."""

    def __init__(self, reason: str, status: int = 0):
        super().__init__(reason)
        self.status = status


def read_stream(lines, end: float = float("inf"), clock=time.time) -> dict:
    """The answer of a streamed request (server-sent events, `data: {...}` lines up to `data: [DONE]`) put together into
    the shape of an answer that was not streamed: content, thoughts and tool calls (their pieces by index), usage."""
    message, calls, usage, finish = {"content": "", "reasoning_content": ""}, {}, None, None
    for raw in lines:
        if clock() > end:
            raise Stop("time limit while the answer streamed")
        line = raw.decode("utf-8", "replace").strip() if isinstance(raw, bytes) else str(raw).strip()
        if not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if data == "[DONE]":
            break
        try:
            chunk = json.loads(data)
        except ValueError:
            continue
        if not isinstance(chunk, dict):
            continue
        if isinstance(chunk.get("error"), (dict, str)):
            raise Stop(f"error in the stream: {str(chunk['error'])[:300]}")
        usage = chunk.get("usage") or usage
        for choice in chunk.get("choices") or []:
            delta = choice.get("delta") if isinstance(choice, dict) else None
            if not isinstance(delta, dict):
                continue
            finish = choice.get("finish_reason") or finish
            for key, into in (("content", "content"), ("reasoning_content", "reasoning_content"),
                              ("reasoning", "reasoning_content")):
                if isinstance(delta.get(key), str):
                    message[into] += delta[key]
            for piece in delta.get("tool_calls") or []:
                if not isinstance(piece, dict):
                    continue
                call = calls.setdefault(piece.get("index", len(calls)),
                                        {"id": "", "type": "function", "function": {"name": "", "arguments": ""}})
                call["id"] = piece.get("id") or call["id"]
                function = piece.get("function") or {}
                call["function"]["name"] += function.get("name") or ""
                call["function"]["arguments"] += function.get("arguments") or ""
    if calls:
        message["tool_calls"] = [calls[i] for i in sorted(calls, key=str)]
    return {"choices": [{"message": message, "finish_reason": finish}], "usage": usage or {}}


def post(path: str, body: dict, end: float = float("inf")) -> dict:
    """The answer of the API. A streamed request (body "stream") counts silence, not length: REQUEST_SECONDS is the
    longest pause between two pieces, the run's `end` the limit of the whole answer, so a slow model is not taken
    for a dead one. An API that answers a streamed request in one piece is read as such."""
    gateway, key = os.environ.get("HUB_GATEWAY", "http://egress:3132"), os.environ.get("HUB_KEY", "")
    request = urllib.request.Request(gateway.rstrip("/") + path, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # the gateway is reached directly
    try:
        with opener.open(request, timeout=REQUEST_SECONDS) as answer:
            if body.get("stream") and "event-stream" in (answer.headers.get("Content-Type") or ""):
                return read_stream(answer, end)
            return json.load(answer)
    except urllib.error.HTTPError as error:
        detail = error.read(2000).decode("utf-8", "replace")
        # Nvidia says 400 "DEGRADED function" while a model is down for a moment: the service's fault, not the request's
        code = 503 if error.code == 400 and "DEGRADED" in detail else error.code
        raise Stop(f"HTTP {code} {detail[:300]}", code) from None
    except (urllib.error.URLError, OSError, ValueError) as error:
        raise Stop(f"not reachable: {type(error).__name__}") from None


def _result_text(content: list[dict]) -> str:
    parts = [c.get("text", "") if c.get("type") == "text" else "[a picture this model can not be shown here]"
             for c in content]
    text = "\n".join(parts)
    return text if len(text) <= MAX_RESULT else text[:MAX_RESULT] + "\n[cut]"


def use_tool(name: str, args, enabled: tuple = ()) -> str:
    try:
        if isinstance(args, str):
            args = json.loads(args or "{}")
        return _result_text(hub_tools.call(name, args, images=False, enabled=enabled))
    except hub_tools.Refused as reason:
        return f"(refused: {reason})"
    except (ValueError, TypeError):
        return "(the arguments must be a JSON object)"
    except OSError:
        return "(the tool could not do it)"


def say(data: dict) -> None:
    print(json.dumps(data), flush=True)


STUCK = ("\n[hub: this has failed repeatedly. Unless you changed something that fixes the cause, do not try it again or "
         "another way to the same end: go on without that part, finish the rest of the task and say in your report "
         "what was not done.]")
FAILS = 3   # the same call failed this often, or this many calls failed one after the other: the note


class Calls:
    """The tool calls of a run: each one is told to the user with its command (`say`), the runner gets what was called
    and what came out (its loop guard, launcher.tool_calls), and what keeps failing gets STUCK behind its result."""

    def __init__(self):
        self.count, self.row, self.failed = 0, 0, {}

    def run(self, name: str, args, enabled: tuple) -> str:
        raw = args if isinstance(args, str) else json.dumps(args, sort_keys=True)
        shown = " ".join(raw.split())[:200]
        say({"thought": f"→ {name} {shown}"})
        result = use_tool(name, args, enabled)
        code = re.match(r"exit code (-?\d+)", result)
        failed = bool(code and code[1] != "0") or result.startswith(("(refused:", "(the "))
        self.count += 1
        call = f"{name}:{raw} {hashlib.sha256(result.encode()).hexdigest()[:12]}"
        note = {"call": call, "id": f"hub-{self.count}"}
        if not failed:
            self.row = 0
        else:
            self.row += 1
            lines = result.strip().splitlines()
            note["thought"] = f"✗ {lines[0]}: {' '.join(lines[-1].split())[:200]}" if len(lines) > 1 else f"✗ {lines[0][:200]}"
            self.failed[name, raw] = self.failed.get((name, raw), 0) + 1
            if self.failed[name, raw] >= FAILS or self.row >= FAILS:
                result += STUCK
        say(note)
        return result


def ask(body: dict, end: float, clock=time.time, sleep=time.sleep, first: bool = False) -> dict:
    """`post` the request; a transient failure (TRANSIENT) is tried again after RETRY_PAUSES while the run has time.
    Every pause is told as a thought, so the runner sees the run is alive. An API that refuses the `first` request
    streamed (STREAM) gets it once more without; the caller sees it in `body` (the keys are gone) and keeps it so.
    Later a refusal means something else (the conversation got too long) and is not sent again."""
    for pause in (*RETRY_PAUSES, None):
        try:
            return post("/v1/chat/completions", body, end)
        except Stop as stop:
            if first and body.get("stream") and stop.status in (400, 404, 422):
                for key in STREAM:
                    body.pop(key, None)
                return ask(body, end, clock, sleep)
            if pause is None or stop.status not in TRANSIENT or clock() + pause > end:
                raise
            say({"thought": f"The AI's service did not answer ({stop}); asking again in {pause} seconds."})
            sleep(pause)
    raise Stop("not reachable")   # not reached: the last pause is None


def _size(messages: list[dict]) -> int:
    return sum(len(str(m.get("content") or "")) + len(json.dumps(m.get("tool_calls") or "")) for m in messages)


def shrink(messages: list[dict], context: int = 0) -> None:
    """Shorten all tool results but the newest KEEP_RESULTS in place (SHORTENED): what was sent before is sent again with
    every step. With a known context window (tokens) also the newer ones, oldest first and never the newest, until the
    conversation fits CONTEXT_SHARE of it. Native results are "tool" messages, text-mode results are user messages
    that hold <tool-result>."""
    results = [m for m in messages[1:] if m.get("role") == "tool"
               or (m.get("role") == "user" and str(m.get("content", "")).startswith("<tool-result"))]

    def cut(message: dict) -> None:
        text = str(message.get("content") or "")
        if len(text) > OLD_RESULT + len(SHORTENED) and not text.endswith(SHORTENED):
            message["content"] = text[:OLD_RESULT] + SHORTENED
    for message in results[:-KEEP_RESULTS] if len(results) > KEEP_RESULTS else []:
        cut(message)
    budget = int(context * CONTEXT_SHARE * CHARS_PER_TOKEN)
    for message in results[:-1] if budget else []:
        if _size(messages) <= budget:
            break
        cut(message)


def _tool_names(tools: list[dict]) -> str:
    return "\n".join(f"- {t['name']}: {t['description']}" for t in tools)


def loop(prompt: str, model: str, job: str, turns: int, seconds: int, clock=time.time, sleep=time.sleep,
         context: int = 0, native_tools: bool | None = None) -> dict:
    """`context` (tokens, 0: unknown) and `native_tools` (False: the model is known not to call tools the API's way,
    None: unknown) are what the hub knows of the model (HUB_CONTEXT, HUB_NATIVE)."""
    enabled = JOB_TOOLS.get(job, ())
    tools = hub_tools.schemas(enabled)
    native = bool(tools)
    messages = [{"role": "user", "content": prompt}]
    if tools and native_tools is False:   # known to fail the API's way: the text way from the first request on
        native = False
        messages[0] = {"role": "user", "content": TEXT_RULE + _tool_names(tools) + "\n\n" + prompt}
    tokens_in = tokens_out = cached = 0
    went_out = False
    end = clock() + seconds
    asked_again = False
    made = Calls()
    streaming = True
    for step in range(max(1, turns)):
        if clock() > end:
            return {"ok": False, "text": "", "tokens_in": tokens_in, "tokens_out": tokens_out, "cache_read": cached,
                    "outcome": "time", "error": "time limit"}
        shrink(messages, context)
        body = {"model": model, "messages": messages, **(STREAM if streaming else {})}
        if native:
            body["tools"] = [{"type": "function", "function": {"name": t["name"], "description": t["description"],
                                                               "parameters": t["inputSchema"]}} for t in tools]
        if step == turns - 1 and job.startswith("chat-") and len(messages) > 1:
            messages.append({"role": "user", "content": LAST_STEP})
            if native:
                body["tool_choice"] = "none"   # the tools stay named: some APIs refuse earlier calls without them
        try:
            data = ask(body, end, clock, sleep, first=len(messages) == 1)
            streaming = "stream" in body
        except Stop as stop:
            # this model or API can not call tools: say them as text. Only at the first request: later a 400 means
            # something else (the conversation got too long, a bad call) and the tools that worked stay as they are.
            if native and stop.status in (400, 404, 422) and len(messages) == 1:
                native, streaming = False, True   # the refusal may have been the tools' alone: try streaming again
                messages[0] = {"role": "user", "content": TEXT_RULE + _tool_names(tools) + "\n\n" + prompt}
                continue
            return {"ok": False, "text": "", "tokens_in": tokens_in, "tokens_out": tokens_out, "cache_read": cached,
                    "outcome": "refused", "error": str(stop)}
        if not isinstance(data, dict):
            data = {}
        usage = data.get("usage") or {}
        tokens_in += int(usage.get("prompt_tokens") or 0)
        tokens_out += int(usage.get("completion_tokens") or 0)
        cached += int((usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0)
        say({"usage_so_far": {"tokens_in": tokens_in, "tokens_out": tokens_out, "cache_read": cached}})
        choice = (data.get("choices") or [{}])[0]
        message = (choice.get("message") if isinstance(choice, dict) else None) or {}
        if not isinstance(message, dict):
            message = {}
        thought = message.get("reasoning_content") or message.get("reasoning")
        if isinstance(thought, str) and thought.strip():
            say({"thought": thought.strip()})
        text = message.get("content") if isinstance(message.get("content"), str) else ""
        calls = [c for c in (message.get("tool_calls") or []) if isinstance(c, dict)]
        if native and calls:
            messages.append({"role": "assistant", "content": text or None, "tool_calls": calls})
            for item in calls:
                function = item.get("function") or {}
                name = function.get("name", "")
                messages.append({"role": "tool", "tool_call_id": item.get("id", ""),
                                 "content": made.run(name, function.get("arguments") or "{}", enabled)})
            continue
        found = _TEXT_TOOL.findall(text) if tools and not native else []
        if found:
            results = []
            for name, args in found[:5]:
                results.append(f'<tool-result name="{name}">\n{made.run(name, args.strip(), enabled)}\n</tool-result>')
            messages += [{"role": "assistant", "content": text}, {"role": "user", "content": "\n\n".join(results)}]
            continue
        if not text.strip() and not asked_again and usage.get("completion_tokens") and step < turns - 1:
            asked_again = True
            messages.append({"role": "user", "content": NO_ANSWER})
            continue
        return {"ok": bool(text.strip()), "text": text, "tokens_in": tokens_in, "tokens_out": tokens_out,
                "cache_read": cached, "outcome": "finished", "error": "" if text.strip() else "empty answer"}
    return {"ok": False, "text": "", "tokens_in": tokens_in, "tokens_out": tokens_out, "cache_read": cached,
            "outcome": "steps", "error": "Too many steps"}


def main() -> int:
    model, job = os.environ.get("HUB_MODEL", ""), os.environ.get("HUB_JOB", "")
    turns, seconds = os.environ.get("HUB_TURNS", "12"), os.environ.get("HUB_SECONDS", "180")
    context, native = os.environ.get("HUB_CONTEXT", "0"), {"yes": True, "no": False}.get(os.environ.get("HUB_NATIVE", ""))
    if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/@+-]{0,99}", model) or job not in JOB_TOOLS
            or not turns.isdigit() or not seconds.isdigit() or not context.isdigit()):
        say({"ok": False, "text": "", "tokens_in": 0, "tokens_out": 0, "outcome": "usage_error", "error": "bad settings"})
        return 0
    try:
        say(loop(sys.stdin.read(), model, job, int(turns), int(seconds), context=int(context), native_tools=native))
    except Exception as error:   # noqa: BLE001 - the runner reads one last line in every case, never a guess
        # without token numbers: the ledger then counts the last usage_so_far line (launcher.usage_of)
        say({"ok": False, "text": "", "outcome": "crashed", "error": f"the hub's tool loop broke off: {type(error).__name__}"})
    return 0


if __name__ == "__main__":
    sys.exit(main())
