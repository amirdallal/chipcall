"""tools/scrub.py never prints the private text it found, not even when it is in a file or folder name.

Run: python -m unittest discover -s tests/install
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRUB = ROOT / "tools" / "scrub.py"
# Built at run time, so this file itself holds no address for the scrub to find.
DOMAIN = "@".join(["", "example-corp.com"])
ADDRESS, OTHER = "jane.doe" + DOMAIN, "john.roe" + DOMAIN


class ScrubOutput(unittest.TestCase):
    def scan(self, build):
        with tempfile.TemporaryDirectory() as tmp:
            build(Path(tmp))
            return subprocess.run([sys.executable, str(SCRUB), "check", tmp, "--secrets-only"],
                                  capture_output=True, text=True, encoding="utf-8")

    def assert_hidden(self, result):
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertTrue(result.stdout.strip(), "a hit must still be reported")
        self.assertNotIn(ADDRESS, result.stdout + result.stderr)

    def test_an_address_in_a_file_name_is_not_printed(self):
        self.assert_hidden(self.scan(lambda d: (d / ("notes-for-%s.txt" % ADDRESS)).write_text("hi\n")))

    def test_an_address_in_a_folder_name_is_not_printed_for_files_inside_it(self):
        def build(d):
            (d / ADDRESS).mkdir()
            (d / ADDRESS / "keys.txt").write_text("mail %s\n" % OTHER, encoding="utf-8")
        result = self.scan(build)
        self.assert_hidden(result)
        self.assertNotIn(OTHER, result.stdout)
        self.assertIn("keys.txt", result.stdout)


if __name__ == "__main__":
    unittest.main()
