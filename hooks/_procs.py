"""Process lookups for the heavy-job queue: which processes a backgrounded command started, and whether
they still run. Standard library only, on Windows, macOS and Linux.

A backgrounded Bash call reports back at launch, so its PostToolUse hook cannot free the slot. Instead it
records the processes the session's shell started for that command (and their children), each with its
start time, and the queue frees the slot once all of them have exited. The start time guards against a
recycled pid keeping a slot held by a stranger.
"""
import os
import re
import subprocess


def process_table():
    """[(pid, ppid, command line)] for every visible process; [] when the table cannot be read."""
    try:
        if os.name == "nt":
            script = ("Get-CimInstance Win32_Process | ForEach-Object { "
                      "\"$($_.ProcessId)`t$($_.ParentProcessId)`t$($_.CommandLine)\" }")
            argv, sep = ["powershell", "-NoProfile", "-NonInteractive", "-Command", script], "\t"
        else:
            argv, sep = ["ps", "-A", "-ww", "-o", "pid=,ppid=,command="], None
        text = subprocess.run(argv, capture_output=True, text=True, errors="replace", timeout=8,
                              stdin=subprocess.DEVNULL).stdout
    except Exception:
        return []
    rows = []
    for line in text.splitlines():
        parts = line.strip().split(sep, 2)
        if len(parts) >= 2 and parts[0].strip().isdigit() and parts[1].strip().isdigit():
            rows.append((int(parts[0]), int(parts[1]), parts[2] if len(parts) > 2 else ""))
    return rows


def normalize(text):
    """Shells re-quote a command, so compare without quotes, backslashes, slashes or extra spaces."""
    return " ".join(re.sub(r"[\"'\\/]", " ", text or "").split())


def launched_pids(command, table=None, me=None, depth=4):
    """PIDs whose command line holds `command`, started by this hook's parent or one of its next few
    ancestors (the hook runs under the program that launched the background shell), plus their children."""
    want = normalize(command)
    if not want:
        return []
    want = " %s " % want  # whole words: `npm test` must not match a sibling's `npm test:other`
    table = process_table() if table is None else table
    parent = {pid: ppid for pid, ppid, _ in table}
    me = os.getpid() if me is None else me
    node, hits = parent.get(me), []
    for _ in range(depth):
        if not node:
            break
        hits = [pid for pid, ppid, cmd in table
                if ppid == node and pid != me and want in " %s " % normalize(cmd)]
        if hits:
            break
        node = parent.get(node)
    found, frontier = list(hits), list(hits)
    while frontier:
        kids = [pid for pid, ppid, _ in table if ppid in frontier and pid not in found]
        found += kids
        frontier = kids
    return found


if os.name == "nt":
    import ctypes
    from ctypes import wintypes

    _k = ctypes.WinDLL("kernel32", use_last_error=True)
    _k.OpenProcess.restype = wintypes.HANDLE
    _k.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    _k.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    _k.CloseHandle.argtypes = (wintypes.HANDLE,)
    _k.GetProcessTimes.argtypes = (wintypes.HANDLE,) + (ctypes.POINTER(wintypes.FILETIME),) * 4
    _QUERY, _SYNC = 0x1000, 0x00100000  # PROCESS_QUERY_LIMITED_INFORMATION, SYNCHRONIZE

    def _open(pid):
        handle = _k.OpenProcess(_QUERY | _SYNC, False, int(pid))
        return handle, (0 if handle else ctypes.get_last_error())

    def start_time(pid):
        handle, _err = _open(pid)
        if not handle:
            return None
        try:
            times = [wintypes.FILETIME() for _ in range(4)]
            if not _k.GetProcessTimes(handle, *[ctypes.byref(t) for t in times]):
                return None
            return str((times[0].dwHighDateTime << 32) | times[0].dwLowDateTime)
        finally:
            _k.CloseHandle(handle)

    def _running(pid, group=False):
        handle, err = _open(pid)
        if not handle:
            return err != 87  # ERROR_INVALID_PARAMETER: no such process; access denied counts as alive
        try:
            return _k.WaitForSingleObject(handle, 0) == 0x102  # WAIT_TIMEOUT: still running
        finally:
            _k.CloseHandle(handle)
else:
    def start_time(pid):
        try:
            with open("/proc/%d/stat" % int(pid)) as f:
                return f.read().rsplit(")", 1)[1].split()[19]
        except OSError:
            pass
        try:
            out = subprocess.run(["ps", "-o", "lstart=", "-p", str(int(pid))], capture_output=True,
                                 text=True, timeout=5, stdin=subprocess.DEVNULL).stdout.strip()
            return out or None
        except Exception:
            return None

    def _running(pid, group=False):
        try:
            (os.killpg if group else os.kill)(int(pid), 0)
        except ProcessLookupError:
            return False
        except OSError:
            return True  # EPERM: it exists, we just may not signal it
        return True


def alive(pid, started=None, group=False):
    """Conservative: running unless there is clear proof it ended or the pid now names another process."""
    if not _running(pid, group):
        return False
    if started and not group:
        now = start_time(pid)
        if now is not None and now != started:
            return False
    return True


def group_leaders(pids):
    """On POSIX, the pids that lead their own process group. Workers a background shell leaves behind
    stay in its group, so the group keeps the slot until they exit too."""
    if os.name == "nt":
        return []
    out = []
    for pid in pids:
        try:
            if os.getpgid(pid) == pid:
                out.append(pid)
        except OSError:
            pass
    return out
