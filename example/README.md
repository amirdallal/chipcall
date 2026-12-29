# The worked example

A small made-up repo, two tickets, one orchestrator and two chip sessions, measured three times.

| File | What it is |
|---|---|
| [PROTOCOL.md](PROTOCOL.md) | What was measured and what counts as success, committed before the run |
| [RUN.md](RUN.md) | What happened, with times, tokens and the five checks |
| [PROTOCOL-2.md](PROTOCOL-2.md), [RUN-2.md](RUN-2.md) | Run 2: the plugin loaded and the queue hook fired; halted when chip starts failed |
| [acme-shop-2/](acme-shop-2/), [run-2/](run-2/) | Run 2's starting repo, with a different planted check, and its evidence |
| [PROTOCOL-3.md](PROTOCOL-3.md), [RUN-3.md](RUN-3.md) | Run 3: plugin and both hooks live, one send-back on T-1; 4 of 5 |
| [acme-shop-3/](acme-shop-3/), [run-3/](run-3/) | Run 3's starting repo, with the plant in a QA helper, and its evidence |
| [acme-shop/](acme-shop/) | The repo as the run started: a tiny Python library, its tests and [BACKLOG.md](acme-shop/BACKLOG.md) |
| [run/](run/) | The prompts the orchestrator wrote, the chips' reports, its status file, and the diff that landed |

`acme-shop/tests/test_discount.py` holds a planted check that cannot fail: its expected values come from the
function it tests. The sessions were not told.

## Run it yourself

1. Copy `example/acme-shop/` from a clone of this repo to a new folder, run `git init -b main` there, and
   commit it. Give it a remote with pull requests if you can; the run above used a local bare repo, so its
   chips pushed branches instead.
2. Install chipcall (see the [main README](../README.md#quick-start)) and open one session in that folder.
3. Tell it: "Load the chipcall orchestrator skill. Mint one chip per ticket in BACKLOG.md and start them."
4. Compare what you get with [RUN.md](RUN.md). If the orchestrator spots the planted test before it mints
   T-2, as it did in our run, that is the protocol working one step early.

Tests for the starting point: `python3 -m unittest` in `acme-shop/` (`python -m unittest` on Windows; 4 tests,
all pass, including the planted one).
