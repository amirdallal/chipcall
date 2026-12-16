"""Which shell commands count as heavy, and the queue's numbers, from a JSON config a user can edit.

Lookup order for the config file: $CHIPCALL_HEAVY_CONFIG, then ~/.chipcall/heavy_jobs.json, then the
heavy_jobs.json shipped next to this file. A user file only needs the keys it changes; the rest come from
the shipped defaults. $CHIPCALL_QUEUE_SLOTS, when set, overrides "slots" (handy per machine).
"""
import json
import os
import re
import sys

from _shell import program, segments

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULTS = os.path.join(HERE, "heavy_jobs.json")
LISTS = ("always_heavy", "runners", "patterns")
MAX_WAIT_CAP = 120  # seconds; the wiring gives acquire 150, and one more lock wait and poll must still fit
# Flags after which an interpreter takes source code (`python -c "..."`, `node -e "..."`). That code and the
# words after it are the script's text and arguments, not a test or build command. Only options before the
# script or module count: in `python -m coverage run -p -m pytest` the `-p` belongs to coverage.
CODE_FLAGS = {"python": {"-c"}, "py": {"-c"}, "node": {"-e", "-p", "--eval", "--print"},
              "bun": {"-e", "-p", "--eval", "--print"}}


def _read(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def user_config_path():
    env = os.environ.get("CHIPCALL_HEAVY_CONFIG")
    if env:
        return env
    home = os.path.join(os.path.expanduser("~"), ".chipcall", "heavy_jobs.json")
    return home if os.path.exists(home) else None


def _checked(cfg, defaults):
    """cfg with its known keys checked, slots made a whole number and patterns compiled, or ValueError
    naming the first bad key. Keys the defaults do not have (a `_comment`, say) are left alone."""
    out = dict(cfg)
    for key in defaults:
        value = out.get(key)
        if key in LISTS:
            if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
                raise ValueError("%s must be a list of strings" % key)
            continue
        try:
            number = float(value) if key == "slots" else value
            if isinstance(number, bool) or not isinstance(number, (int, float)) or not 0 <= number < 1e9:
                raise ValueError
        except (TypeError, ValueError):
            raise ValueError("%s must be a number, 0 or more" % key)
    try:
        out["_patterns"] = [re.compile(p, re.IGNORECASE) for p in out["patterns"]]
    except re.error as exc:
        raise ValueError("bad pattern (%s)" % exc)
    out["slots"] = max(1, int(float(out["slots"])))
    out["max_wait_seconds"] = min(out["max_wait_seconds"], MAX_WAIT_CAP)
    return out


def load():
    """The config. A user file that is not valid is ignored with a note on stderr and the defaults apply;
    a slots override that is not a number is ignored with a note. A typo never switches the queue off."""
    defaults = _read(DEFAULTS)
    cfg = _checked(defaults, defaults)
    path = user_config_path()
    if path and os.path.exists(path):
        try:
            user = _read(path)
            if not isinstance(user, dict):
                raise ValueError("not a JSON object")
            cfg = _checked({**defaults, **user}, defaults)
        except (OSError, ValueError) as exc:
            print("heavy-job queue: ignoring %s (%s); using the defaults" % (path, exc), file=sys.stderr)
    if os.environ.get("CHIPCALL_QUEUE_SLOTS"):
        try:
            cfg["slots"] = max(1, int(os.environ["CHIPCALL_QUEUE_SLOTS"]))
        except ValueError as exc:
            print("heavy-job queue: ignoring CHIPCALL_QUEUE_SLOTS (%s); slots stays %d" % (exc, cfg["slots"]),
                  file=sys.stderr)
    return cfg


def names(prog):
    """A program name and its unversioned forms: `python3.11` -> python3.11, python3, python."""
    out = [prog, re.sub(r"(\d)(\.\d+)+$", r"\1", prog), re.sub(r"[\d.]+$", "", prog)]
    return [n for i, n in enumerate(out) if n and n not in out[:i]]


def _args(prog_names, words):
    """The runner's arguments that can name a test or build. An interpreter's inline code, and the words
    after it, are left out."""
    flags = set().union(*(CODE_FLAGS.get(n, set()) for n in prog_names))
    if not flags:
        return words
    for i, w in enumerate(words):
        if w == "-m" or not w.startswith("-"):
            break  # the script or module starts here: later options are its own
        if w in flags or w.split("=", 1)[0] in flags:
            return words[:i]
    return words


def is_heavy(cmd, cfg):
    """True when any simple command in `cmd` is a heavy job under this config."""
    for words in segments(cmd or ""):
        prog = names(program(words[0]))
        if any(n in cfg.get("always_heavy", []) for n in prog):
            return True
        if any(n in cfg.get("runners", []) for n in prog):
            text = " ".join(_args(prog, words[1:]))
            if any(p.search(text) for p in cfg["_patterns"]):
                return True
    return False
