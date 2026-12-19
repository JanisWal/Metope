"""The models an AI offers to the user, asked with his own credential once a day (new models appear
in the drop-down by themselves). Standard library only. The hub turns the raw lists into its catalog (web/app/models.py).

- Claude: `GET https://api.anthropic.com/v1/models` with the user's sign-in token.
- Mistral: `GET https://api.mistral.ai/v1/models` with the user's key.
- ChatGPT: asked by Codex itself in a container with a ticket (runner.Runner._chatgpt_models), never by code here.
Each asks only its own AI's fixed address over TLS; nothing of the answer but the list goes to the hub.

A further AI's API mostly lists names only. What it does not say (thinks, tools, what it answers with) is looked up in
the public model directory DIRECTORY (`enrich`): one download a day, matched here, so nothing about the user or his list
leaves the server.
"""
import json
import re
import time
import urllib.error
import urllib.request

ADDRESSES = {"claude": "https://api.anthropic.com/v1/models?limit=100",
             "mistral": "https://api.mistral.ai/v1/models"}


DIRECTORY = "https://models.dev/api.json"
_DIRECTORY_SECONDS = 86400
_cache: tuple[float, dict] = (0.0, {})


def _plain(name: str) -> str:
    """"moonshotai/Kimi-K3.1:free" -> "kimik31": the model itself, whoever offers it."""
    return re.sub(r"[^a-z0-9]", "", name.split("/")[-1].split(":")[0].lower())


def _facts(entries: list[dict]) -> dict:
    """What several offers of a model in the directory say, leaning to "can": tools if any says so. "offers" is how
    many there are: how common the model is."""
    out = {"offers": len(entries)}
    thinks = [e["reasoning"] for e in entries if isinstance(e.get("reasoning"), bool)]
    tools = [e["tool_call"] for e in entries if isinstance(e.get("tool_call"), bool)]
    outputs = {o for e in entries for o in ((e.get("modalities") or {}).get("output") or []) if isinstance(o, str)}
    if thinks:
        out["supports_thinking"] = 2 * sum(thinks) >= len(thinks)
    if tools:
        out["supports_tools"] = any(tools)
    if outputs:
        out["output_modalities"] = sorted(outputs)
    inputs = {i for e in entries for i in ((e.get("modalities") or {}).get("input") or []) if isinstance(i, str)}
    if inputs:
        out["input_modalities"] = sorted(inputs)
    windows = [int((e.get("limit") or {}).get("context") or 0) for e in entries if isinstance(e.get("limit"), dict)]
    if any(w > 0 for w in windows):
        out["context"] = min(w for w in windows if w > 0)   # the smallest any host gives: safe wherever it runs
    released = [e["release_date"] for e in entries if isinstance(e.get("release_date"), str)]
    if released:
        out["release_date"] = min(released)   # the first time anybody offered it
    return out


def directory(opener=urllib.request.urlopen, now=time.time) -> dict:
    """{plain name: facts} of the public directory, asked once a day; {} (or the last one) when it can not be read."""
    global _cache
    if _cache[1] and now() - _cache[0] < _DIRECTORY_SECONDS:
        return _cache[1]
    try:
        request = urllib.request.Request(DIRECTORY, headers={"Accept": "application/json", "User-Agent": "model-list"})
        with opener(request, timeout=60) as answer:
            data = json.loads(answer.read(30_000_000))
        found: dict[str, list] = {}
        for offer in data.values():
            for slug, model in (offer.get("models") or {}).items():
                found.setdefault(_plain(slug), []).append(model)
        _cache = (now(), {name: _facts(entries) for name, entries in found.items()})
    except (OSError, ValueError, AttributeError, TypeError) as error:
        print(f"runner: model directory: {type(error).__name__}", flush=True)
    return _cache[1]


def enrich(listed: list[dict], known: dict) -> list[dict]:
    """A further AI's list as the hub takes it: only the fields it reads, what the API says itself first, the rest from
    the directory."""
    out = []
    for item in listed[:500]:
        slug = str(item.get("id") or "")[:100]
        facts = dict(known.get(_plain(slug), {}))
        parameters = item.get("supported_parameters")
        if isinstance(parameters, list):
            facts.update(supports_tools="tools" in parameters, supports_thinking="reasoning" in parameters)
        shape = item.get("architecture") if isinstance(item.get("architecture"), dict) else {}
        for key in ("input_modalities", "output_modalities"):
            if isinstance(shape.get(key), list):
                facts[key] = shape[key]
        facts.update({k: item[k] for k in ("supports_tools", "supports_thinking") if isinstance(item.get(k), bool)})
        if isinstance(item.get("context_length"), int) and item["context_length"] > 0:   # what the API says itself
            facts["context"] = item["context_length"]
        if isinstance(item.get("model_type"), str):
            facts["model_type"] = item["model_type"]
        out.append({"id": slug, **facts})
    return out


def fetch(provider: str, secret: str, opener=urllib.request.urlopen) -> list[dict]:
    """The raw list of an AI ("data" of its answer). OSError when it can not be asked (refused, down)."""
    headers = {"Authorization": f"Bearer {secret}", "Accept": "application/json"}
    if provider == "claude":   # a sign-in token of `claude setup-token` needs the OAuth beta header
        headers.update({"anthropic-version": "2023-06-01", "anthropic-beta": "oauth-2025-04-20"})
    request = urllib.request.Request(ADDRESSES[provider], headers=headers, method="GET")
    try:
        with opener(request, timeout=30) as answer:
            data = json.load(answer)
    except (urllib.error.URLError, ValueError) as error:
        raise OSError(f"model list of {provider}: {type(error).__name__}") from None
    listed = data.get("data") if isinstance(data, dict) else None
    return [m for m in listed or [] if isinstance(m, dict)]
