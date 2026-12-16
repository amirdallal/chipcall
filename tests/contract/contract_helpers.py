"""Shared paths and readers for the contract tests. Standard library only."""
import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROTOCOL = ROOT / "protocol"
SKILLS = ROOT / "skills"
CHIP_CONTRACT = SKILLS / "chip-contract"
ORCHESTRATOR = SKILLS / "orchestrator"
FIELDS_FILE = CHIP_CONTRACT / "references" / "close-out-fields.txt"
VALIDATOR = CHIP_CONTRACT / "scripts" / "check_closeout.py"

FIELD_LINE = re.compile(r"^([A-Z][A-Z_]*):(?:\s|$)")


def load_validator():
    """Import scripts/check_closeout.py as a module without putting skills/ on sys.path."""
    spec = importlib.util.spec_from_file_location("check_closeout", VALIDATOR)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fields():
    """The ordered close-out field names from the one source of truth."""
    return load_validator().load_fields(FIELDS_FILE)


def read(path):
    return Path(path).read_text(encoding="utf-8")


def field_lines(text):
    """Every line that starts with an all-caps field name and a colon, in order."""
    out = []
    for line in text.splitlines():
        m = FIELD_LINE.match(line.strip())
        if m:
            out.append(m.group(1))
    return out


class FrontmatterError(ValueError):
    pass


def parse_frontmatter(text):
    """Parse the flat `key: value` frontmatter a skill uses. Refuses what YAML would read differently."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise FrontmatterError("must start with a --- line")
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        raise FrontmatterError("no closing --- line") from None
    fields_ = {}
    for number, line in enumerate(lines[1:end], start=2):
        if not line.strip():
            continue
        m = re.match(r"^([a-z][a-z0-9-]*):[ ]+(.+)$", line)
        if not m:
            raise FrontmatterError(f"line {number}: not a 'key: value' line")
        key, value = m.group(1), m.group(2).strip()
        if key in fields_:
            raise FrontmatterError(f"line {number}: duplicate key {key}")
        if value.startswith('"'):
            if not value.endswith('"') or len(value) < 2:
                raise FrontmatterError(f"line {number}: unclosed quote")
            inner = value[1:-1]
            if re.search(r'(?<!\\)"', inner):
                raise FrontmatterError(f"line {number}: inner quote must be escaped")
            value = inner.replace('\\"', '"')
        elif ": " in value or value.startswith(("'", "[", "{", ">", "|")):
            raise FrontmatterError(f"line {number}: quote this value")
        fields_[key] = value
    return fields_
