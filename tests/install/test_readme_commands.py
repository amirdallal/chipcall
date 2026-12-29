"""The commands the READMEs tell a reader to type avoid two traps a clean-machine walk hit.

Debian and Ubuntu ship `python3` and no `python`, so a `python ...` command fails there unless the same line
says it is the Windows form. A fenced line that starts with a `$ ` prompt fails when pasted into bash or zsh.

Run: python -m unittest discover -s tests/install
"""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
READMES = ("README.md", "example/README.md")
FENCE = re.compile(r"^```([A-Za-z]*)\s*$")
SHELL_TAGS = {"", "sh", "bash", "shell", "console", "zsh"}
BARE_PYTHON = re.compile(r"(^|&&|;|\|)\s*python\s")
INLINE = re.compile(r"`([^`\n]+)`")


def walk(text):
    """Yield (line number, line, in a shell fence) for every line of a Markdown file."""
    tag = None
    for number, line in enumerate(text.splitlines(), 1):
        match = FENCE.match(line.strip())
        if match:
            tag = match.group(1).lower() if tag is None else None
            continue
        if tag is None:
            yield number, line, False
        elif tag in SHELL_TAGS:
            yield number, line.strip(), True


class ReadmeCommands(unittest.TestCase):
    def test_no_fenced_line_starts_with_a_prompt(self):
        for name in READMES:
            for number, line, fenced in walk((ROOT / name).read_text(encoding="utf-8")):
                if fenced:
                    self.assertFalse(line.startswith("$ "), "%s:%d starts with a `$ ` prompt: %s"
                                     % (name, number, line))

    def test_no_command_calls_bare_python(self):
        for name in READMES:
            for number, line, fenced in walk((ROOT / name).read_text(encoding="utf-8")):
                commands = [line] if fenced else INLINE.findall(line)
                for command in commands:
                    if BARE_PYTHON.search(command) and not (not fenced and "Windows" in line):
                        self.fail("%s:%d says `python`, missing on Debian and Ubuntu: %s" % (name, number, command))

    def test_the_manual_settings_example_runs_on_debian_and_ubuntu(self):
        text = (ROOT / "hooks" / "README.md").read_text(encoding="utf-8")
        example = json.loads(text.split("```json", 1)[1].split("```", 1)[0])
        commands = [h["command"] for groups in example["hooks"].values() for g in groups for h in g["hooks"]]
        self.assertTrue(commands)
        for command in commands:
            self.assertTrue(command.startswith("python3 <kit>/hooks/"), command)
            self.assertTrue((ROOT / command.split()[1].replace("<kit>/", "")).is_file(), command)
        wired = json.loads((ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
        self.assertEqual(sorted(example["hooks"]), sorted(wired))

    def test_quick_start_says_what_to_type_on_windows(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        quick = " ".join(text.split("## Quick start", 1)[1].split("\n## ", 1)[0].split())
        self.assertIn("python3", quick)
        self.assertIn("on Windows type `python`", quick)


if __name__ == "__main__":
    unittest.main()
