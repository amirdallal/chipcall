"""The protocol, both skills and both templates agree with the one close-out field list."""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import contract_helpers as h  # noqa: E402

RULES = [
    "Rule 1. The chip prompt",
    "Rule 2. Stay in lane",
    "Rule 3. Halt if drift",
    "Rule 4. The close-out block",
    "Rule 5. The orchestrator",
    "Rule 6. Lanes and heavy jobs",
    "Rule 7. Running it on the desktop app",
]


def protocol_text():
    return "\n".join(h.read(p) for p in sorted(h.PROTOCOL.glob("*.md")))


class FieldListTest(unittest.TestCase):
    def test_field_list_has_the_required_fields(self):
        required = {"TICKET", "MODEL", "PR", "MERGE_SHA", "SUBJECT", "MUTATION", "NOT_PROVEN",
                    "DRIFT_NOTED", "OUTSTANDING", "RISKS", "WORKTREE", "BRANCH", "LANE"}
        names = h.fields()
        self.assertTrue(required <= set(names), required - set(names))
        self.assertEqual(len(names), len(set(names)), "a field is listed twice")


class ProtocolTest(unittest.TestCase):
    def test_every_rule_heading_is_present_once(self):
        text = protocol_text()
        for rule in RULES:
            self.assertEqual(len(re.findall(r"^## " + re.escape(rule) + r"$", text, re.M)), 1, rule)

    def test_every_part_carries_the_version_and_licence(self):
        versions = set()
        for part in sorted(h.PROTOCOL.glob("*.md")):
            text = h.read(part)
            m = re.search(r"Version: (\d+\.\d+\.\d+)", text)
            self.assertIsNotNone(m, part.name)
            versions.add(m.group(1))
            self.assertIn("CC BY 4.0", text, part.name)
        self.assertEqual(len(versions), 1, versions)
        self.assertIn("Attribution 4.0 International", h.read(h.PROTOCOL / "LICENSE"))

    def test_definition_table_matches_the_field_list(self):
        rows = re.findall(r"^\| `([A-Z][A-Z_]*):` \|", h.read(h.PROTOCOL / "close-out.md"), re.M)
        self.assertEqual(rows, h.fields())

    def test_example_block_matches_and_passes_the_validator(self):
        text = h.read(h.PROTOCOL / "close-out.md")
        example = text.split("## An example block", 1)[1]
        self.assertEqual(h.field_lines(example), h.fields())
        self.assertEqual(h.load_validator().check(example), [])


class TemplatesTest(unittest.TestCase):
    def assert_block(self, path):
        self.assertEqual(h.field_lines(h.read(path)), h.fields(), path.relative_to(h.ROOT))

    def test_close_out_template(self):
        self.assert_block(h.ORCHESTRATOR / "templates" / "close-out.md")

    def test_chip_prompt_template(self):
        self.assert_block(h.ORCHESTRATOR / "templates" / "chip-prompt.md")

    def test_chip_contract_skill(self):
        self.assert_block(h.CHIP_CONTRACT / "SKILL.md")

    def test_chip_prompt_carries_every_clause(self):
        text = h.read(h.ORCHESTRATOR / "templates" / "chip-prompt.md")
        self.assertRegex(text, r"(?m)^<TASK-ID> — <MODEL>$")
        for clause in ("Lane:", "Ground truth", "Scope:", "Precedent to mirror:", "Halt if drift:",
                       "Stay in lane:", "Close-out:", "Do not deploy, and do not ask to deploy"):
            self.assertIn(clause, text)

    def test_orchestrator_skill_runs_the_validator(self):
        text = h.read(h.ORCHESTRATOR / "SKILL.md")
        self.assertIn("scripts/check_closeout.py", text)
        self.assertIn("templates/chip-prompt.md", text)


if __name__ == "__main__":
    unittest.main()
