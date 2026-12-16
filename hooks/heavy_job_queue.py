#!/usr/bin/env python3
"""Heavy-job queue across sessions: at most N heavy commands (tests, builds, browser suites) run at once
on this machine, first come first served.

  heavy_job_queue.py acquire   PreToolUse   (Bash): wait for a slot, or deny with "retry, you keep your place"
  heavy_job_queue.py release   PostToolUse and PostToolUseFailure (Bash): the holder frees its slot
  heavy_job_queue.py end       Stop, SubagentStop, SessionEnd: free whatever foreground slot that agent left

What counts as heavy and the numbers come from heavy_jobs.json (see hooks/README.md). The queue fails
open: if its state cannot be read or locked, the command runs.
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import _heavy_config as config  # noqa: E402
import _procs as procs  # noqa: E402
import _queue_state as qs  # noqa: E402
from _hookio import deny, read_payload  # noqa: E402

def _env_ms(name, default):
    try:
        return int(os.environ.get(name) or default)
    except ValueError:
        return default


def foreground_expiry(tool_input, now, cfg):
    """A foreground call cannot outlive its own timeout without being moved to the background. Claude
    Code's Bash defaults (2 min, at most 10 min) can be raised with BASH_DEFAULT_TIMEOUT_MS and
    BASH_MAX_TIMEOUT_MS, so those count too."""
    default = _env_ms("BASH_DEFAULT_TIMEOUT_MS", 120000)
    cap = max(_env_ms("BASH_MAX_TIMEOUT_MS", 600000), default)
    try:
        ms = int(tool_input.get("timeout") or default)
    except (TypeError, ValueError):
        ms = default
    return now + min(ms, cap) / 1000.0 + cfg.get("foreground_margin_seconds", 60)


def acquire(data, cfg, root):
    ti = data.get("tool_input") or {}
    owner = qs.owner_of(data)
    # Another call from the same agent frees nothing: it may run while the agent's heavy job still runs.
    # A slot whose call never reported back waits for PostToolUse(Failure), Stop or its expiry.
    if not config.is_heavy(ti.get("command") or "", cfg):
        return 0
    key = data.get("tool_use_id") or "%s-%d" % (owner, time.time_ns())
    bg = bool(ti.get("run_in_background"))
    start, first = time.time(), True
    while True:
        try:
            verdict = _poll(ti, cfg, root, owner, key, bg, start, first)
            first = False
        except (qs.LockTimeout, PermissionError):  # Windows: a reader or scanner briefly holds a file
            if time.time() - start > cfg.get("max_wait_seconds", 90):
                raise  # the whole wait went by without a usable queue: main() lets the command run
            verdict = None  # a busy moment: keep our place and look again
        if verdict == "granted":
            return 0
        if verdict:
            deny(verdict)  # printed only after the state was saved
            return 0
        time.sleep(cfg.get("poll_seconds", 2))


def _poll(ti, cfg, root, owner, key, bg, start, first):
    """One look at the queue: "granted", a deny reason, or None to keep waiting."""
    done = qs.finished_slots(root, procs.alive)  # may run `ps`: outside the lock
    now = time.time()
    with qs.locked(root) as state:
        qs.reap(state, now, cfg, done)
        ticket = state["tickets"].get(owner)
        if first and ticket is not None and owner not in qs.in_line(state, start, cfg):
            ticket = None  # its place had lapsed when this call began (retry window over): back of the line
        if ticket is None:
            state["seq"] += 1
            ticket = state["tickets"][owner] = {"seq": state["seq"], "denied_at": 0}
        ticket["last_seen"] = now
        free = cfg["slots"] - len(state["slots"])
        line = qs.in_line(state, now, cfg)
        if free > 0 and owner in line[:free]:
            expires = now + cfg.get("unknown_background_minutes", 10) * 60 if bg \
                else foreground_expiry(ti, now, cfg)
            # No command text: it can hold secrets (`TOKEN=... npm test`) and the queue never needs it.
            state["slots"][key] = {"owner": owner, "bg": bg, "granted": now, "expires": expires}
            del state["tickets"][owner]
            return "granted"
        if now - start < cfg.get("max_wait_seconds", 90):
            return None
        ticket["denied_at"], ticket["last_seen"] = now, 0
        place = line.index(owner) + 1 if owner in line else len(line) + 1
        return ("Heavy-job queue: %d of %d slot(s) busy and you are number %d in line. Your place is kept: "
                "retry the SAME command now (do not split or narrow it); it runs when a slot frees."
                % (len(state["slots"]), cfg["slots"], place))


def moved_to_background(data):
    """A foreground call that hit its timeout was moved to the background: it is still running."""
    resp = data.get("tool_response")
    if isinstance(resp, dict):
        return bool(resp.get("backgroundTaskId"))
    return isinstance(resp, str) and "moved to the background" in resp


def release(data, cfg, root):
    ti = data.get("tool_input") or {}
    key, owner = data.get("tool_use_id"), qs.owner_of(data)
    if not key or key not in qs.read(root)["slots"]:
        return 0
    failed = data.get("hook_event_name") == "PostToolUseFailure"
    if failed or not (ti.get("run_in_background") or moved_to_background(data)):
        with qs.locked(root) as state:
            slot = state["slots"].get(key)
            if slot and slot.get("owner") == owner:  # only the holder frees its slot
                del state["slots"][key]
        return 0
    pids = procs.launched_pids(ti.get("command") or "")  # slow on Windows: outside the lock
    tracked = [[pid, procs.start_time(pid)] for pid in pids]
    now = time.time()
    with qs.locked(root) as state:
        slot = state["slots"].get(key)
        if slot and slot.get("owner") == owner:
            slot["bg"] = True
            if tracked:
                slot.update(pids=tracked, pgids=procs.group_leaders(pids))
            if tracked and all(started for _, started in tracked):
                slot["expires"] = slot["granted"] + cfg.get("background_hold_minutes", 120) * 60
            else:  # nothing to watch, or a pid whose start time is unknown (so a reused pid would count):
                slot["expires"] = now + cfg.get("unknown_background_minutes", 10) * 60  # hold briefly
    return 0


def end(data, cfg, root):
    owner = qs.owner_of(data)
    with qs.locked(root) as state:
        qs.free_foreground(state, owner)
        state["tickets"].pop(owner, None)
    return 0


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "acquire"
    data = read_payload()
    try:
        cfg = config.load()
        root = qs.state_dir()
        if mode == "acquire":
            return acquire(data, cfg, root)
        if mode == "release":
            return release(data, cfg, root)
        if mode == "end":
            return end(data, cfg, root)
    except Exception as exc:  # never block real work because the queue's own state broke
        print("heavy-job queue skipped: %s" % exc, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
