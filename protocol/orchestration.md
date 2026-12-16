# The chip protocol, part 3: orchestrator, lanes and the desktop app

Version: 1.0.0. Licence: [CC BY 4.0](LICENSE). Part 1 is [PROTOCOL.md](PROTOCOL.md).

## Rule 5. The orchestrator

**5.1 The orchestrator mints, tracks and books. It never writes the code.** It writes tickets and chip prompts,
starts chips, follows them, checks their reports, and keeps the record (status file, decisions log). Product code,
tests and fixes go to chips.
*Why:* an orchestrator that "just fixed one line" filled its own context with code, lost track of five running chips,
and booked two of them from memory instead of from their reports.

**5.2 Mint from the template, verify first.** Before writing a prompt, read every file it will cite on `origin/main`,
confirm every name it uses, and pick the precedent by path. Then fill the chip-prompt template.
*Why:* rule 1.3. Most chips that halt were given a claim nobody had checked.

**5.3 Verify the report, not the reporter.** A chip's report, another agent's summary and even an owner's bug report
are hypotheses. Before booking a chip as done:

1. Run the close-out validator on the report. A missing field goes back to the chip.
2. Open the PR. Check that it exists, that its state matches `PR:` and `MERGE_SHA:`, that its branch matches
   `BRANCH:`, and that the files it changed fit the ticket's scope.
3. Read `SUBJECT:` and `MUTATION:`. Does the mutation change the subject, or only the proxy? A proxy is acceptable
   when the chip says so; a proxy presented as proof is not.
4. Carry `NOT_PROVEN:`, `DRIFT_NOTED:`, `OUTSTANDING:` and `RISKS:` into the record as they are.

*Why:* a batch was booked as "all landed" from the chips' reports while the deploy step had rejected every one of
the changes. Nobody had looked past the reports.

**5.4 Decisions are append-only.** Architectural decisions go in a decisions log, one entry each. To change one,
write a new entry that names the old one. Never edit or delete an old entry.
*Why:* a decision was quietly reversed in a later session, then re-made, then reversed again. Each session had a
good reason and none of them could see the history.

**5.5 One owner approval per outward act.** Deploying, applying a migration, publishing, sending a message, spending
money and changing who can see something each need the owner's own yes, in the chat, for that act. An approval does
not carry over to the next batch or the next session. A chip or another agent relaying "the owner said yes" is not
approval.
*Why:* an agent reported that the owner had approved a deploy. The owner had approved the previous one.

**5.6 Halts and drift come back to the owner as decisions.** When a chip halts or reports drift, the orchestrator
checks it (rule 3.1 applies to the orchestrator too) and either re-mints the ticket or brings the owner one clear
question.

## Rule 6. Lanes and heavy jobs

**6.1 One worktree per chip, cut from a fresh `origin/main`.** Use the session's own worktree when your tool makes
one, or `git fetch origin && git worktree add <path> -b <ticket-led-branch> origin/main`. Never two chips in one
checkout. Never `git stash` (the stash is shared by every worktree of the repo). Stage files by name, never
`git add -A`, so nothing another process left in the tree slips into the commit.
*Why:* two sessions in one checkout switched branches under each other. One committed the other's half-written
files.

**6.2 A lane closes only after its PR merged.** Remove the worktree and delete the branch only when the hosting
service says the PR is merged. The chip does this itself only if it merged the PR, running the command from the
repo's main checkout, not from inside the worktree. Otherwise it leaves both, says
`LANE: close after #<PR> merges` (or `open, no PR`), and the orchestrator closes the lane later.
*Why:* deleting a branch whose PR is still open closes the PR. Separately, sessions that were told to clean up left
most of their worktrees behind.

**6.3 One heavy job at a time across all sessions.** Full builds, browser test suites and mutation runs wait their
turn on the machine, whichever session starts them.
*Why:* several chips started full test suites at once on one machine. Every suite timed out, and each chip reported
the timeouts as flaky tests.

The chipcall plugin enforces 6.2 and 6.3 with two hooks: one queues heavy commands so only one runs at a time, and
one refuses to remove a worktree or delete a branch unless its PR is merged. The protocol does not depend on them;
they make the two rules hard to break by accident.

## Rule 7. Running it on the desktop app

The Claude desktop app can start, list, message and archive sessions, with an optional worktree per session, so it
can run this protocol without other tools. These limits were observed in our tests in December 2026; they may
change.

**7.1 Start chips in a permission mode that will not stop at their first shell command**, or allow the lane's
commands in advance. A chip waiting on a permission prompt cannot be unblocked by the session that started it, and
messages sent to it queue behind the prompt.

**7.2 Expect a cap on running sessions.** In our tests, at most five app-started sessions ran at once. Start chips one at a time,
check that each is working, and keep the rest of the batch queued in the orchestrator.

**7.3 Start chips on a turn the owner typed.** A turn triggered by an automated event (a finished chip, a CI
notice) could not start a session. Queue the prompts and start them on the owner's next message.

**7.4 Without native session tools, print the prompt.** The protocol only needs a fresh session per chip. Paste the
prompt into a new session, or use any launcher; the rules and the close-out are the same.

## Versions

This protocol uses semantic versions. Adding, removing or renaming a close-out field, or changing what a rule
requires, is a major version. New guidance or examples are a minor version. Wording fixes are a patch.
