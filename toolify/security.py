"""In-memory sliding-window rate limiting (per process)."""
import threading, time
from flask import abort, current_app, request


lock = threading.Lock()


def too_many(name, limit, seconds=300, key=None, add=True):
    with lock:
        hits = current_app.extensions.setdefault("hits", {})
        slot, now = (name, key or request.remote_addr), time.time()
        recent = [t for t in hits.pop(slot, []) if now - t < seconds]
        blocked = len(recent) >= limit
        if add and not blocked:
            recent.append(now)
        hits[slot] = recent
        if len(hits) > 10000:
            hits.pop(next(iter(hits)))
        return blocked


def throttle(name, limit, seconds=300, key=None):
    if too_many(name, limit, seconds, key):
        abort(429, "Too many requests. Wait a few minutes and try again.")
