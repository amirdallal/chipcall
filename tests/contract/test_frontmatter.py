"""Both skills carry frontmatter that parses, with a name that matches the folder and a description."""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import contract_helpers as h  # noqa: E402

SKILL_DIRS = [h.CHIP_CONTRACT, h.ORCHESTRATOR]


def doc(*lines):
    return "\n".join(["---", *lines, "---", "", "# Body"]) + "\n"


class SkillFrontmatterTest(unittest.TestCase):
    def test_both_skills_exist(self):
        found = sorted(p.parent.name for p in h.SKILLS.glob("*/SKILL.md"))
        self.assertEqual(found, sorted(d.name for d in SKILL_DIRS))

    def test_frontmatter_parses_and_names_match(self):
        for folder in SKILL_DIRS:
            with self.subTest(skill=folder.name):
                fields = h.parse_frontmatter(h.read(folder / "SKILL.md"))
                self.assertEqual(fields.get("name"), folder.name)
                self.assertRegex(fields["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
                self.assertEqual(fields.get("license"), "MIT")
                description = fields.get("description", "")
                self.assertGreater(len(description), 80)
                self.assertLessEqual(len(description), 1024)
                self.assertRegex(description, r"^Load ", "the description says when to load the skill")

    def test_no_private_product_names_in_skill_names(self):
        for folder in SKILL_DIRS:
            self.assertIsNone(re.search(r"claude|anthropic", folder.name, re.I))


class ParserTest(unittest.TestCase):
    def test_reads_plain_and_quoted(self):
        fields = h.parse_frontmatter(doc("name: demo", 'description: "Says: hi, \\"quoted\\""'))
        self.assertEqual(fields, {"name": "demo", "description": 'Says: hi, "quoted"'})

    def refused(self, text, needle):
        with self.assertRaises(h.FrontmatterError) as cm:
            h.parse_frontmatter(text)
        self.assertIn(needle, str(cm.exception))

    def test_refusals(self):
        self.refused("name: demo\n", "must start")
        self.refused("---\nname: demo\n", "no closing")
        self.refused(doc("description: Does this: and that"), "quote this value")
        self.refused(doc("name: a", "name: b"), "duplicate")
        self.refused(doc('description: "open'), "unclosed quote")
        self.refused(doc("  - item"), "not a 'key: value' line")


if __name__ == "__main__":
    unittest.main()
