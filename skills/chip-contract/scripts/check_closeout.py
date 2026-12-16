#!/usr/bin/env python3
"""Check the shape of a chip's close-out block.

Usage:
    python check_closeout.py REPORT_FILE
    python check_closeout.py -          (read the report from standard input)

Reads the last close-out block in the report (it starts at the last line that begins with the first field,
TICKET:) and checks it against the field list in ../references/close-out-fields.txt:

- every field is present, in order, and has a value (a line that does not start with a field name
  continues the field above it, until a blank line);
- MUTATION names a failure the change caused (failed, red, an error or assertion, `!=`), a number that
  moved, says the check is a proxy, or says the chip halted. Anything else, such as "tests passed
  locally" or "none", is refused. This is a word check, not proof: a person still reads the line;
- LANE is `closed`, `close after #<number> merges` or `open, no PR`.

Exit 0 when the block is well formed, 1 when it is not (one problem per line on standard output),
2 for a usage or file error, including a file that is not UTF-8 (a byte order mark is fine).
It checks shape only: whether the claims are true is the orchestrator's job. Standard library only.
"""
import re
import sys
from pathlib import Path

FIELDS_FILE = Path(__file__).resolve().parent.parent / "references" / "close-out-fields.txt"

# A MUTATION value that says no more than "it passed" is not a mutation (protocol rule 4.4).
PASS_ONLY = re.compile(
    r"^(all\s+)?(the\s+)?(unit\s+)?(tests?|checks?|ci|suite|build)(\s+(are|is|were|was))?\s*"
    r"(pass(es|ed|ing)?|green|ok|succeed(s|ed)?)\.?$|^(green|n/?a|-+)$",
    re.IGNORECASE,
)
# What a real MUTATION carries (protocol rule 4.4): the failure the change caused, a number that moved,
# or the plain statement that the check is a proxy or that the chip halted.
EVIDENCE = re.compile(
    r"\bfail|\bred\b|\berror|assert|exception|traceback|!=|\bmoved\b|\bfrom\s+\S+\s+to\s+\S+|\bproxy\b|\bhalted\b",
    re.IGNORECASE,
)
# "no failures", "0 failed", "without errors" say the opposite of a failure.
NEGATED = re.compile(r"\b(no|0|zero|without|never|nothing)\s+(\w+\s+)?(fail\w*|errors?|red|exceptions?)\b",
                     re.IGNORECASE)
LANE_FORM = re.compile(r"^(closed|close after #\d+ merges|open, no PR)$")
LINE = re.compile(r"^([A-Z][A-Z_]*):[ \t]*(.*?)\s*$")


def load_fields(path=FIELDS_FILE):
    """Return the ordered field names from the field-list file."""
    names = []
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line and not line.startswith("#"):
            names.append(line)
    return names


def find_block(lines, first_field):
    """Return the lines from the last line that starts with `first_field:` to the end."""
    start = None
    for i, line in enumerate(lines):
        if line.strip().lstrip("﻿").startswith(first_field + ":"):
            start = i
    return None if start is None else lines[start:]


def check(text, fields=None):
    """Return a list of problems with the report's close-out block (empty when it is well formed)."""
    fields = fields or load_fields()
    block = find_block(text.splitlines(), fields[0])
    if block is None:
        return [f"no close-out block: no line starts with {fields[0]}:"]
    found = []
    values = {}
    first = {}
    current = None
    for line in block:
        m = LINE.match(line.strip().lstrip("﻿"))
        if m and m.group(1) in fields:
            if m.group(1) in values:
                return [f"{m.group(1)}: appears twice in the block"]
            current = m.group(1)
            found.append(current)
            values[current] = first[current] = m.group(2)
        elif not line.strip():
            current = None
        elif current:  # a wrapped value: the evidence may be on this line
            values[current] = (values[current] + " " + line.strip()).strip()
    problems = [f"{name}: missing" for name in fields if name not in values]
    problems += [f"{name}: empty" for name in fields if name in values and not values[name]]
    present = [name for name in fields if name in values]
    if not problems and found != present:
        problems.append("fields are out of order; expected: " + ", ".join(fields))
    mutation = values.get("MUTATION", "")
    if mutation and (PASS_ONLY.match(mutation) or not EVIDENCE.search(NEGATED.sub("", mutation))):
        problems.append("MUTATION: names no failure; name the change that turned the check red and the "
                        "failure seen, or say the check is a proxy")
    lane = first.get("LANE", "")
    if lane and not LANE_FORM.match(lane):
        problems.append("LANE: must be 'closed', 'close after #<PR> merges' or 'open, no PR'")
    return problems


def main(argv):
    if len(argv) != 2:
        print("usage: python check_closeout.py REPORT_FILE  (or - for standard input)", file=sys.stderr)
        return 2
    try:
        data = sys.stdin.buffer.read() if argv[1] == "-" else Path(argv[1]).read_bytes()
        text = data.decode("utf-8-sig")
    except OSError as err:
        print(f"cannot read {argv[1]}: {err}", file=sys.stderr)
        return 2
    except UnicodeDecodeError as err:
        print(f"cannot read {argv[1]}: not UTF-8 text ({err.reason} at byte {err.start})", file=sys.stderr)
        return 2
    problems = check(text)
    for problem in problems:
        print(problem)
    if not problems:
        print("close-out OK")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
