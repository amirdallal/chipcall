"""The close-out validator refuses a block that is missing a field or carries no proof."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import contract_helpers as h  # noqa: E402

V = h.load_validator()

GOOD = {
    "TICKET": "T-12",
    "MODEL": "OPUS",
    "PR": "#48",
    "MERGE_SHA": "not merged",
    "SUBJECT": "the checkout total for a cart with a percentage discount",
    "MUTATION": "removed the discount line from checkout_total(); test_discount_applied failed with 100 != 90",
    "NOT_PROVEN": "no real payment provider call",
    "DRIFT_NOTED": "none",
    "OUTSTANDING": "none",
    "RISKS": "saved carts keep the old total until edited",
    "WORKTREE": "/work/acme-shop-T-12",
    "BRANCH": "t-12-percentage-discount",
    "LANE": "close after #48 merges",
}


def report(values, names=None, preamble="Done. Summary of the work.\n\n"):
    names = names or h.fields()
    return preamble + "\n".join(f"{n}: {values[n]}" if n in values else "" for n in names) + "\n"


class ValidatorTest(unittest.TestCase):
    def test_good_block_passes(self):
        self.assertEqual(V.check(report(GOOD)), [])

    def test_sample_covers_every_field(self):
        self.assertEqual(list(GOOD), h.fields())

    def test_each_missing_field_fails(self):
        for name in h.fields():
            with self.subTest(field=name):
                values = {k: v for k, v in GOOD.items() if k != name}
                problems = V.check(report(values))
                self.assertTrue(problems, name)
                if name != h.fields()[0]:
                    self.assertIn(f"{name}: missing", problems)

    def test_empty_field_fails(self):
        self.assertIn("SUBJECT: empty", V.check(report(dict(GOOD, SUBJECT=""))))

    def test_pass_only_mutation_fails(self):
        for value in ("tests pass", "All tests passed.", "CI green", "green", "n/a", "the suite is green"):
            with self.subTest(value=value):
                problems = V.check(report(dict(GOOD, MUTATION=value)))
                self.assertTrue(any(p.startswith("MUTATION:") for p in problems), problems)

    def test_success_only_mutation_fails_whatever_the_wording(self):
        for value in ("tests passed locally", "Tests passed!", "All 82 tests passed", "all checks passed on CI",
                      "none", "ran the suite, no failures", "0 failed, 82 passed"):
            with self.subTest(value=value):
                problems = V.check(report(dict(GOOD, MUTATION=value)))
                self.assertTrue(any(p.startswith("MUTATION:") for p in problems), problems)

    def test_each_documented_good_mutation_passes(self):
        for value in ("set the expiry window to 0 days; test_expired_carts_removed failed, 3 carts left",
                      "planted a fourth reachable page; the page count moved from 3 to 4",
                      "changed `>=` to `>`; test_threshold went red (AssertionError: 499 != 0)"):
            with self.subTest(value=value):
                self.assertEqual(V.check(report(dict(GOOD, MUTATION=value))), [])

    def test_a_continuation_line_belongs_to_its_field(self):
        text = report(dict(GOOD, MUTATION="removed the discount line from checkout_total()")).replace(
            "\nNOT_PROVEN:", "\n  test_discount_applied failed with 100 != 90\nNOT_PROVEN:")
        self.assertEqual(V.check(text), [])
        text = report(dict(GOOD, MUTATION="removed the discount line")).replace(
            "\nNOT_PROVEN:", "\n  then all tests passed\nNOT_PROVEN:")
        self.assertTrue(any(p.startswith("MUTATION:") for p in V.check(text)))

    def test_proxy_statement_is_a_correct_answer(self):
        value = "could not produce one; this check is a proxy, it proves the code compiles against the migrations"
        self.assertEqual(V.check(report(dict(GOOD, MUTATION=value))), [])

    def test_halted_chip_can_fill_the_block(self):
        halted = dict(GOOD, PR="none, halted before a PR", MERGE_SHA="not merged",
                      MUTATION="none, halted before a check existed", LANE="open, no PR",
                      OUTSTANDING="halted: the prompt's column does not exist on origin/main")
        self.assertEqual(V.check(report(halted)), [])

    def test_lane_forms(self):
        self.assertEqual(V.check(report(dict(GOOD, LANE="closed"))), [])
        self.assertEqual(V.check(report(dict(GOOD, LANE="open, no PR"))), [])
        self.assertTrue(V.check(report(dict(GOOD, LANE="done"))))
        self.assertTrue(V.check(report(dict(GOOD, LANE="close after #<PR> merges"))))

    def test_out_of_order_fails(self):
        names = h.fields()
        swapped = names[:4] + [names[5], names[4]] + names[6:]
        self.assertTrue(any("out of order" in p for p in V.check(report(GOOD, swapped))))

    def test_duplicate_field_fails(self):
        text = report(GOOD) + "RISKS: again\n"
        self.assertTrue(any("twice" in p for p in V.check(text)))

    def test_no_block_fails(self):
        self.assertTrue(V.check("All done, tests pass."))

    def test_last_block_is_the_one_checked(self):
        quoted = "The prompt asked for:\nTICKET:\nMODEL:\n\n"
        self.assertEqual(V.check(report(GOOD, preamble=quoted)), [])


class CommandLineTest(unittest.TestCase):
    def run_cli(self, *args, stdin=None):
        return subprocess.run([sys.executable, str(h.VALIDATOR), *args], input=stdin,
                              capture_output=True, text=True, encoding="utf-8")

    def test_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            good = Path(tmp) / "good.txt"
            good.write_text(report(GOOD), encoding="utf-8")
            bad = Path(tmp) / "bad.txt"
            bad.write_text(report({k: v for k, v in GOOD.items() if k != "MUTATION"}), encoding="utf-8")
            self.assertEqual(self.run_cli(str(good)).returncode, 0)
            result = self.run_cli(str(bad))
            self.assertEqual(result.returncode, 1)
            self.assertIn("MUTATION: missing", result.stdout)
            self.assertEqual(self.run_cli(str(Path(tmp) / "absent.txt")).returncode, 2)
        self.assertEqual(self.run_cli().returncode, 2)

    def test_reads_standard_input(self):
        self.assertEqual(self.run_cli("-", stdin=report(GOOD)).returncode, 0)

    def test_byte_order_mark_and_crlf_are_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bom.txt"
            path.write_bytes(b"\xef\xbb\xbf" + report(GOOD, preamble="").replace("\n", "\r\n").encode("utf-8"))
            result = self.run_cli(str(path))
            self.assertEqual(result.returncode, 0, result.stdout)
            stdin = subprocess.run([sys.executable, str(h.VALIDATOR), "-"], input=path.read_bytes(),
                                   capture_output=True)
            self.assertEqual(stdin.returncode, 0, stdin.stdout)

    def test_bytes_that_are_not_utf8_are_a_file_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.txt"
            path.write_bytes(b"\xff" + report(GOOD).encode("utf-8"))
            result = self.run_cli(str(path))
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
