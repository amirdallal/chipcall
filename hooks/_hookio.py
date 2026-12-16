"""Small shared pieces for chipcall's hooks: read the hook's JSON from stdin and print a deny.

Claude Code hands every hook a JSON object on stdin. A PreToolUse hook refuses a tool call by printing a
JSON object whose hookSpecificOutput says "deny" and gives a reason, then exiting 0.
"""
import json
import sys


def read_payload(stream=None):
    """The hook's input as a dict; {} when stdin is empty or not JSON."""
    try:
        data = json.load(stream or sys.stdin)
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def deny(reason, out=None):
    """Print a PreToolUse deny with this reason. The caller then exits 0."""
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": reason,
    }}), file=out or sys.stdout)
