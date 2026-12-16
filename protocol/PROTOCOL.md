# The chip protocol

Version: 1.0.0
Licence: [CC BY 4.0](LICENSE). You may copy, change and share this text, including commercially, if you credit
the chipcall project and say what you changed. The skills and scripts in this repo are under the MIT licence.

This protocol is for running AI coding work as **one orchestrator session and many disposable working sessions**.
Each working session does one ticket in its own git worktree, opens a pull request, and ends with a fixed report.
The orchestrator plans, hands out tickets, checks the reports and keeps the record. It never writes the code.

Every rule below was written after something went wrong. Each one names the kind of incident that made it, so you
can judge whether it applies to you.

## Words used here

| Word | Means |
|---|---|
| Owner | The person who owns the repo and the decisions. The only source of approval. |
| Orchestrator | The one long-lived session that writes tickets, starts working sessions and books their results. |
| Chip | One working session for one ticket. It starts fresh, does the ticket, reports and is thrown away. |
| Chip prompt | The full text a chip starts from. It is the chip's whole knowledge of the task. |
| Lane | A chip's own git worktree and branch, cut from `origin/main`. |
| Close-out | The fixed block of fields at the end of a chip's final report. |
| Heavy job | A command that loads the whole machine: a full build, a browser test suite, a mutation run. |
| Mint | Write a chip prompt from the template and start the chip. |
| Book | Record a chip's result as done, after checking its close-out against the pull request. |
| Drift | The prompt disagrees with what is really on `origin/main` (rule 3). |
| Unrelated problem | Something wrong outside the ticket that a chip notices (rule 2.4). |
| Ticket-led branch | A branch whose name starts with the ticket id, for example `t-12-percentage-discount`. |
| Turn | One exchange in a session: a message in, the session's work and reply out. |

The examples use a fictional repo, `acme-shop`, and ticket ids like `T-12`.

## The rules at a glance

| Rule | In short | Where |
|---|---|---|
| 1. The chip prompt | One fixed shape; self-contained; every fact checked on `origin/main` | this file |
| 2. Stay in lane | Do the ticket. Do not deploy, do not tidy others' work, report drift | this file |
| 3. Halt if drift | Re-check `origin/main` before calling the prompt wrong; stop if it still disagrees | this file |
| 4. The close-out block | Fixed fields, including proof that the check can fail | [close-out.md](close-out.md) |
| 5. The orchestrator | Mints, tracks and books; checks the report against the PR | [orchestration.md](orchestration.md) |
| 6. Lanes and heavy jobs | One worktree per chip; close only after merge; one heavy job at a time | [orchestration.md](orchestration.md) |
| 7. Running it on the desktop app | Permission mode, the session cap, which turns can start a chip | [orchestration.md](orchestration.md) |

## Rule 1. The chip prompt

**1.1 The first line is `<TASK-ID> — <MODEL>`.** For example `T-12 — OPUS`. A plain hyphen (`T-12 - OPUS`)
is accepted. The model is chosen per ticket and stated, never left to a default.
*Why:* reports that did not say which model did the work could not be compared, and a ticket that needed careful
judgment was quietly run on the cheapest model.

**1.2 The prompt is self-contained.** A chip starts with none of the orchestrator's conversation. Everything it needs
is in the prompt, or in a file the prompt names that is **committed** on `origin/main`.
*Why:* a prompt pointed at a draft that existed only in the orchestrator's working copy. The chip could not see it,
guessed its contents, and built against the guess.

**1.3 Ground truth is verified, with paths.** Every path, function, table, column, setting and route the prompt names
was read on `origin/main` by the person or session writing the prompt, and the prompt says where.
`git fetch origin && git show origin/main:<path>` is the check. A summary from another session is not ground truth.
*Why:* a prompt repeated a column name from an earlier report. The column did not exist. The chip wrote code and
tests against it, the tests passed against a mock, and the error surfaced only in production.

**1.4 The scope is numbered.** Concrete steps, in order, each one checkable. The last step says how the work lands
(commit, pull request, and whether the chip may merge).
*Why:* chips given a paragraph of intent did part of it, or more than it, and their reports could not be matched to
what was asked.

**1.5 The prompt names a precedent by path.** The existing file the chip should mirror, for example
`acme-shop/tests/cart/test_totals.py`, not "follow the usual test style".
*Why:* without one, each chip invented its own structure and review had to untangle three conventions.

**1.6 The prompt carries rules 2, 3 and 4 in full** (stay in lane, halt if drift, the close-out block), not a link to
them. The template in `skills/orchestrator/templates/chip-prompt.md` carries rules 2 and 3, rule 4's fields
and what SUBJECT, MUTATION and NOT_PROVEN mean. It also carries rule 4.7, the validator command, so a chip
without the chip-contract skill can run the same check the orchestrator runs (rule 5) before it reports.
*Why:* chips whose worktree sat outside the folder that held the shared rules never loaded those rules, and made up
their own report format.

## Rule 2. Stay in lane

**2.1 Do not deploy, and do not ask to deploy.** Open the pull request, and merge it only if the prompt says so.
The same goes for anything coupled to a deploy, such as applying a database migration: ship the migration file,
never apply it. In the report, say `merged, deploy owed` or `PR open`, never "live" and never "ready to deploy?".
*Why:* a chip told only "do not deploy" ended every run by asking whether to deploy, which cost the owner the same
round trip the rule was meant to save.

**2.2 Do not do other sessions' bookkeeping.** No edits to the shared status file, decisions log, tracker or another
ticket's notes, unless the prompt assigns it.
*Why:* two chips updated the same status file at the same time and one silently overwrote the other's entry.

**2.3 Clean up your own lane and nothing else.** Remove your own worktree and branch only as rule 6.2 allows.
Never remove another worktree, delete another branch, prune, or run a sweep.
*Why:* a session tidied "stale" branches and deleted one whose pull request was still open, which closed the PR.

**2.4 Report unrelated problems outside the ticket; do not fix them, and do not ask whether to.** One line in the report is
the whole duty. The orchestrator decides whether it becomes a ticket.
*Why:* a chip fixed an unrelated bug on the way. The fix was unreviewed, collided with another chip working on the
same file, and nobody could trace which ticket had changed the behaviour.

## Rule 3. Halt if drift

**3.1 Re-verify before calling the prompt wrong.** When something in the prompt seems false, fetch and read the real
state: `git fetch origin && git show origin/main:<path>`. Your worktree may be behind.
*Why:* a chip read its own stale worktree, concluded that the prompt described code that did not exist, and rewrote
it. The code had landed on `main` an hour earlier. The two versions conflicted.

**3.2 If it still disagrees, stop and report.** Name the claim, the path you read, and what you found. Do not work
around it.
*Why:* a chip that found the prompt's premise false built a workaround that matched neither the prompt nor the code,
and the review passed it because the tests were green.

**3.3 A halt is a correct result.** A chip that halts with a clear reason has done its job. Its close-out says
`halted` in `OUTSTANDING` and still fills every field.
