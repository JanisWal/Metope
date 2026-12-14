"""Limits wrong password guesses per client IP (standard library and SQLite only).

Only the IP is counted, never the e-mail address, so nobody can lock the owner out by guessing
at his address. Rule: MAX_FAILURES wrong passwords within WINDOW_SECONDS lock that IP for
LOCK_SECONDS. Login and the password check before deleting a project share one counter.
A correct password does not reset the counter: otherwise an attacker with an account of his
own could log in between guesses. The counter simply runs out with the window.

Password checks go through `checking`: only CHECK_SLOTS at a time. Each check takes 16 MiB (users.SCRYPT_*), so
many parallel tries would fill the web service's memory, and tries that all start before the first failure is
counted would get past the lock.
"""
import ipaddress
import os
import socket
import threading
import time
from contextlib import contextmanager

from fastapi import Request

from . import db

MAX_FAILURES = 10            # generous: a real user may mistype many times
WINDOW_SECONDS = 30 * 60     # failures older than this are forgotten
LOCK_SECONDS = 60 * 60       # how long an IP stays locked
CHECK_SLOTS = 2              # password checks at the same time (16 MiB each; the web service has 256 MiB)
CHECK_WAIT = 15              # seconds a check waits for a slot; after that it is answered like a short lock
BUSY_SECONDS = 60            # what the caller is told to wait when no slot came free
_checks = threading.BoundedSemaphore(CHECK_SLOTS)

# The functions below take a key: the IP for passwords, "forgot:" + IP for requests of a reset mail
# (each kind has its own counter).


# The tunnel's host name (HUB_TRUSTED_PROXY, new installs: "tunnel", 27.11.2026). Where the hub's port is open in the
# home network, anybody there could send CF-Connecting-IP himself and dodge the lock with a new made-up address for
# every guess; then the header counts only on requests from the tunnel's container. Empty (the live Pi, whose port
# is only open on the Pi itself): the header always counts, as before.
TRUSTED_PROXY = os.environ.get("HUB_TRUSTED_PROXY", "").strip()
# The gate in front of the web service (28.11.2026, gate/nginx.conf): every request comes from it, so it names the real
# peer (the tunnel or a visitor in the home network) in X-Hub-Peer, set by itself every time. Believed only from the gate.
GATE = os.environ.get("HUB_GATE", "").strip()
_found: dict[str, tuple[str | None, float]] = {}


def _address_of(name: str) -> str | None:
    """The address of a container name (cached a minute: a container made again gets a new one)."""
    now = time.time()
    cached = _found.get(name)
    if cached is None or now - cached[1] > 60:
        try:
            cached = (socket.gethostbyname(name), now)
        except OSError:
            cached = (None, now)
        _found[name] = cached
    return cached[0]


def peer(request: Request) -> str:
    """Who opened the connection: behind the gate the peer it names, else the connection's own address."""
    host = request.client.host if request.client else ""
    if GATE and host and host == _address_of(GATE):
        named = request.headers.get("x-hub-peer", "").strip()
        if named:
            return named
    return host or "unknown"


def gate_https(request: Request) -> bool:
    """Did the request come through the gate's HTTPS door (gate/tls.conf)? Only the gate sets X-Hub-Https; at its
    other door it removes what a visitor sent."""
    host = request.client.host if request.client else ""
    return bool(GATE and host and host == _address_of(GATE) and request.headers.get("x-hub-https") == "1")


def via_proxy(request: Request) -> bool:
    """Did this request come from the tunnel (so its forwarded headers may be believed)?"""
    if not request.headers.get("cf-connecting-ip"):
        return False
    if not TRUSTED_PROXY:
        return True
    return peer(request) == _address_of(TRUSTED_PROXY)


def client_ip(request: Request) -> str:
    """The visitor's IP. Behind the Cloudflare tunnel the real address is in CF-Connecting-IP
    (Cloudflare sets it itself; believed only from the tunnel, `via_proxy`)."""
    forwarded = request.headers.get("cf-connecting-ip", "").strip()
    return network_of(forwarded if forwarded and via_proxy(request) else peer(request))


def network_of(address: str) -> str:
    """The unit a visitor is counted as: an IPv4 address, or the /64 of an IPv6 address (one visitor owns a whole /64, so
    counting single addresses would let a guesser change address with every try)."""
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return address
    return str(ipaddress.ip_network(f"{ip}/64", strict=False).network_address) + "/64" if ip.version == 6 else address


def seconds_locked(ip: str, now: float | None = None) -> int:
    """Seconds this IP stays locked, 0 if it may try."""
    now = int(time.time() if now is None else now)
    with db.connect() as conn:
        row = conn.execute("SELECT locked_until FROM login_attempts WHERE ip = ?", (ip,)).fetchone()
    return max(0, row["locked_until"] - now) if row else 0


def record_failure(ip: str, now: float | None = None) -> None:
    """Count one wrong password; lock the IP when the limit is reached."""
    now = int(time.time() if now is None else now)
    with db.connect() as conn:
        conn.execute(
            "DELETE FROM login_attempts WHERE locked_until <= ? AND window_start <= ?",
            (now, now - WINDOW_SECONDS),
        )
        row = conn.execute(
            "SELECT failures, window_start FROM login_attempts WHERE ip = ?", (ip,)
        ).fetchone()
        if row is None or now - row["window_start"] > WINDOW_SECONDS:
            failures, start = 1, now
        else:
            failures, start = row["failures"] + 1, row["window_start"]
        locked_until = now + LOCK_SECONDS if failures >= MAX_FAILURES else 0
        conn.execute(
            "INSERT INTO login_attempts (ip, failures, window_start, locked_until) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(ip) DO UPDATE SET failures = excluded.failures, "
            "window_start = excluded.window_start, locked_until = excluded.locked_until",
            (ip, failures, start, locked_until),
        )


def minutes(seconds: int) -> int:
    """Whole minutes for the message, rounded up (at least 1)."""
    return max(1, -(-seconds // 60))


@contextmanager
def checking(*keys: str):
    """A slot for one password check. Yields the seconds the caller must wait (0: check now), read inside the slot;
    the caller records a failure before it leaves the block. So at most CHECK_SLOTS checks run at once and a burst of
    parallel tries is counted one after the other."""
    if not _checks.acquire(timeout=CHECK_WAIT):
        yield BUSY_SECONDS
        return
    try:
        yield max((seconds_locked(key) for key in keys), default=0)
    finally:
        _checks.release()
