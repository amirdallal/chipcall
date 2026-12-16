"""The heavy-job queue's shared state: one JSON file, changed only while holding the OS file lock.

state.json = {"seq": n,
              "slots":   {tool_use_id: {"owner", "bg", "granted", "expires", "pids", "pgids"}},
              "tickets": {owner: {"seq", "last_seen", "denied_at"}}}

An owner is one agent thread: the session id plus the subagent id when there is one, so a subagent
waits in line on its own and never frees its parent's slot.
"""
import json
import os
import sys
import time
from contextlib import contextmanager

from _filelock import FileLock, LockTimeout  # noqa: F401  (LockTimeout is part of this module's API)


class UnsafeFolder(Exception):
    """The queue folder is a link or belongs to someone else: not worth waiting for, the hook fails open."""


def state_dir():
    """A fixed per-user folder on local disk. $CHIPCALL_QUEUE_DIR wins (tests use it). Not the temp
    folder: TMP/TEMP/TMPDIR can differ between sessions, which would split the queue in two."""
    if os.environ.get("CHIPCALL_QUEUE_DIR"):
        return os.environ["CHIPCALL_QUEUE_DIR"]
    home = os.path.expanduser("~")
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or os.path.join(home, "AppData", "Local")
    elif sys.platform == "darwin":
        base = os.path.join(home, "Library", "Caches")
    else:
        base = os.environ.get("XDG_CACHE_HOME") or os.path.join(home, ".cache")
    return os.path.join(base, "chipcall", "queue")


def prepare(root):
    os.makedirs(root, mode=0o700, exist_ok=True)
    if os.name != "nt":
        st = os.lstat(root)
        if os.path.islink(root) or st.st_uid != os.getuid():
            raise UnsafeFolder("queue folder %s is a link or not yours" % root)
    return root


def owner_of(data):
    agent = data.get("agent_id") or ""
    return "%s/%s" % (data.get("session_id") or "no-session", agent)


def empty():
    return {"seq": 0, "slots": {}, "tickets": {}}


class BadState(ValueError):
    """state.json is there but is not a queue state (truncated or edited by hand)."""


def _shaped(data):
    """True when parsed JSON has the queue state's shape: the keys it has are the right types and every
    slot and ticket is an object."""
    if not isinstance(data, dict):
        return False
    if not all(isinstance(data.get(k, v), type(v)) for k, v in empty().items()):
        return False
    return all(isinstance(x, dict) for part in ("slots", "tickets") for x in data.get(part, {}).values())


def read(root, strict=False):
    """The state as last saved. Saves replace the file in one step, so a read sees the old or the new
    state; on Windows a read that collides with the replace gets PermissionError and tries again.
    A file that is not a queue state reads as empty, or raises BadState when `strict`."""
    path = os.path.join(root, "state.json")
    for attempt in range(10):
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            if not _shaped(data):
                raise BadState("not a queue state")
            for key, value in empty().items():
                data.setdefault(key, value)
            return data
        except FileNotFoundError:
            return empty()
        except PermissionError:
            time.sleep(0.02 * (attempt + 1))
        except ValueError:
            if strict:
                raise BadState(path)
            return empty()
    raise PermissionError("could not read %s" % path)


def write(root, state):
    path = os.path.join(root, "state.json")
    tmp = "%s.%d.tmp" % (path, os.getpid())
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)  # only this user reads the queue
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(state, f)
    _replace(tmp, path)


def _replace(src, dst):
    for attempt in range(10):  # virus scanners and readers on Windows briefly hold the file
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(0.02 * (attempt + 1))


@contextmanager
def locked(root, timeout=5.0):
    """Hold the queue's mutex and yield the state; it is saved when the block ends without error.
    The lock file itself is never deleted: a recreated file would let two processes hold "the" lock."""
    prepare(root)
    with FileLock(os.path.join(root, "queue.lock"), timeout=timeout):
        try:
            state = read(root, strict=True)
        except BadState:
            state = quarantine(root)
        yield state
        write(root, state)


def quarantine(root):
    """Move a state file that does not parse to state.json.bad, say so, and start from an empty queue.
    The slots it held cannot be read back, so their jobs may overlap the next ones until they finish."""
    path = os.path.join(root, "state.json")
    _replace(path, path + ".bad")
    print("heavy-job queue: %s was not a queue state; moved it to state.json.bad and started an empty "
          "queue" % path, file=sys.stderr)
    return empty()


def finished(slot, alive):
    """A background slot whose recorded processes have all exited."""
    pids = slot.get("pids") or []
    if not slot.get("bg") or not pids:
        return False
    if any(alive(pid, started) for pid, started in pids):
        return False
    return not any(alive(g, group=True) for g in slot.get("pgids") or [])


def finished_slots(root, alive):
    """Keys of background slots whose processes all exited. Looking at processes can be slow (it may run
    `ps`), so this runs before taking the lock, on the last saved state."""
    return {key for key, slot in read(root)["slots"].items() if finished(slot, alive)}


def reap(state, now, cfg, done=()):
    """Drop expired slots, the finished ones in `done` (from finished_slots), and abandoned tickets."""
    for key, slot in list(state["slots"].items()):
        if now > slot.get("expires", 0) or key in done:
            del state["slots"][key]
    ttl = cfg.get("ticket_ttl_seconds", 900)
    for owner, t in list(state["tickets"].items()):
        if now - max(t.get("last_seen", 0), t.get("denied_at", 0)) > ttl:
            del state["tickets"][owner]


def in_line(state, now, cfg):
    """Owners currently in line, first come first: those polling right now, and those denied a moment ago
    (their place is held for `keep_place_seconds` so a retry finds it)."""
    live, grace = cfg.get("live_seconds", 15), cfg.get("keep_place_seconds", 30)
    line = [(t["seq"], owner) for owner, t in state["tickets"].items()
            if now - t.get("last_seen", 0) <= live or now - t.get("denied_at", 0) <= grace]
    return [owner for _, owner in sorted(line)]


def free_foreground(state, owner):
    """Free every foreground slot this agent holds. Only `end` calls it: when the agent stops, none of
    its foreground commands still runs."""
    for key, slot in list(state["slots"].items()):
        if slot.get("owner") == owner and not slot.get("bg"):
            del state["slots"][key]
