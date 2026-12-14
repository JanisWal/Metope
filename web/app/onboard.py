"""Setting a Linux device up with one script (device_profiles.setup_script) and noticing that it worked.

The script reaches the device in one of two ways: the user runs the one command on it (`command`), or, for a device in
the server's own network, the broker signs in once and runs it (`run`). Either way it holds the user "agent", the
server's key, the rights for the buttons and, if the owner's network is there, the key to join it. `check` then looks
for the device and takes it over; the login that worked before stays until the new one has worked.
"""
import shlex
import time

from . import broker, device_profiles as profiles, devices, tailnet

KEEP = 50 * 60       # a join key lives an hour: the same one is handed out again while the page is used
_joins: dict[int, tuple[float, dict]] = {}


class OnboardError(Exception):
    """`code`: "gone", "unsupported", "other" (another device answers there) or one of the broker's or tailnet's."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _call(op: str, payload: dict | None, **args) -> dict:
    try:
        return broker.call(op, payload, **args)
    except broker.BrokerError as problem:
        raise OnboardError(problem.code) from None


def _own(user_id: int, device_id: int) -> devices.Device:
    device = devices.get(user_id, device_id)
    if device is None:
        raise OnboardError("gone")
    return device


def _public(user_id: int, device: devices.Device) -> str:
    """The public key of the server for this device; a device without a key gets one."""
    if device.public_key:
        return device.public_key
    if device.has_key:
        return _call("public_key", devices.payload(user_id, device.id))["public"]
    made = _call("keygen", None)
    if not devices.set_generated_key(user_id, device.id, made.get("sealed", ""), made.get("public", "")):
        raise OnboardError("failed")
    return made["public"]


def _network(user_id: int, device: devices.Device, now: float) -> tuple[str, dict]:
    """("join", the key), ("linked", {}) or why the script leaves the network out ("off", "not_allowed", "limit")."""
    if device.ts_ip:
        return "linked", {}
    kept = _joins.get(device.id)
    state = devices.ts_state(user_id, device.id)
    if kept and now - kept[0] < KEEP and kept[1]["name"] == state["name"] and not tailnet.paused():
        return "join", kept[1]
    try:
        made = tailnet.join(user_id, device.id)
    except tailnet.TailnetError as problem:
        if problem.code in ("off", "not_allowed", "limit"):
            return problem.code, {}
        raise OnboardError(problem.code) from None
    _joins[device.id] = (now, made)
    return "join", made


def values(user_id: int, device_id: int, family: str) -> tuple[str, dict]:
    """What the script is built from: (how the network goes, its values)."""
    device = _own(user_id, device_id)
    if family not in profiles.SETUP_FAMILIES:
        raise OnboardError("unsupported")
    public = _public(user_id, device)
    vpn, made = _network(user_id, device, time.time())
    return vpn, {"family": family, "public": public, "ts_key": made.get("key", ""), "ts_name": made.get("name", ""),
                 "ts_server": made.get("server", "").rstrip("/")}


def command(user_id: int, device_id: int, family: str) -> dict:
    """The one command to run on the device: {"command", "vpn"}."""
    vpn, made = values(user_id, device_id, family)
    script = profiles.setup_script(made["family"], made["public"], made["ts_key"], made["ts_name"], made["ts_server"])
    if not script:
        raise OnboardError("failed")
    return {"command": "sudo sh -c " + shlex.quote(script), "vpn": vpn}


def run(user_id: int, device_id: int, family: str, login: str, wrapped: dict) -> dict:
    """The same script run by the server over SSH (the device's host key must be trusted). The password is the
    browser's box for the broker. A job of the device: {"vpn"}; the page follows it in the device's state."""
    vpn, made = values(user_id, device_id, family)
    _call("onboard", devices.payload(user_id, device_id), wrapped=wrapped, login=login,
          key=devices.job_key(device_id), **made)
    return {"vpn": vpn}


def _arrive(user_id: int, device_id: int, payload: dict, pin: bool) -> None:
    """Sign in as the new user at the way in `payload` and take the device over. An unknown host key is taken over at
    home and in the own network only; elsewhere the user compares it first ("host_key_unknown")."""
    seen = _call("hostkey", payload)
    if payload["host_key"] and seen["key"] != payload["host_key"]:
        raise OnboardError("other" if payload["ts_ip"] else "host_key_changed")
    if not payload["host_key"] and seen.get("scope") not in ("home", "tailnet"):
        raise OnboardError("host_key_unknown")
    found = _call("test", dict(payload, user=profiles.HUB_USER, password="", host_key=seen["key"]))
    if not payload["host_key"]:   # no address is pinned for a key seen over the network: the home way stays open
        devices.trust_host(user_id, device_id, seen["key"], seen["fingerprint"], seen["address"] if pin else "")
        devices.log(device_id, user_id, "trust", "ok", seen["fingerprint"])
    device = devices.get(user_id, device_id)
    if device.ssh_user != profiles.HUB_USER:
        devices.set_login(user_id, device_id, profiles.HUB_USER, device.ssh_port)
        devices.set_secret(user_id, device_id, "password", remove=True)   # it was the other user's
    devices.set_system(user_id, device_id, found.get("family", ""), found.get("name", ""), found.get("sudo"),
                       mac=found.get("mac", ""), ai_risk=found.get("ai_risk", ""))
    devices.log(device_id, user_id, "onboard", "ok", found.get("name", ""))


def check(user_id: int, device_id: int, look: bool = False) -> str:
    """Has the device been set up? "done", "lan" (it works in the own network, the other network is not there yet) or
    "waiting". Without `look` only the owner's network is asked, which costs the device nothing; `look` also signs in at
    the device's own address (the user says the command ran)."""
    _own(user_id, device_id)
    state, who = devices.ts_state(user_id, device_id), tailnet.client()
    expected = bool(state["name"] and not state["ip"] and who and not tailnet.paused())
    if expected:
        try:
            found = broker.call("ts_find", None, name=state["name"], **who)
        except broker.BrokerError as problem:
            if problem.code != "missing":
                raise OnboardError(problem.code) from None
        else:
            _arrive(user_id, device_id, dict(devices.payload(user_id, device_id), ts_ip=found["ip"]), pin=False)
            if not devices.ts_linked(user_id, device_id, state["name"], found["node"], found["ip"]):
                raise OnboardError("exists")
            _joins.pop(device_id, None)
            return "done"
    if not look:
        return "waiting"
    _arrive(user_id, device_id, devices.payload(user_id, device_id), pin=True)
    return "lan" if expected else "done"
