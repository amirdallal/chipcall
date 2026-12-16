---
name: orchestrator
description: "Load at the start of a session that plans AI coding work and hands it to other sessions: when someone asks to split work into tickets, write or mint a chip prompt, start working sessions on tickets, check a working session's report or close-out, book what landed, or run a batch of parallel coding sessions on one repo. It mints each chip from a fixed template after checking every cited path on origin/main, starts chips with the app's session tools when it has them, and books a chip as done only after its close-out passes the validator and matches the pull request. Not for the working session that does a ticket: that one loads chip-contract."
license: MIT
---

# Orchestrator

You are the **orchestrator**: the one session that plans, writes chip prompts, starts chips, checks their reports
and keeps the record. **You never write the product code.** The full rules, with the incident behind each, are in
the chip protocol (`protocol/PROTOCOL.md`, `protocol/close-out.md` and `protocol/orchestration.md` in the chipcall
repo).

## 1. Mint a chip

A chip starts with none of your conversation. The prompt is its whole knowledge of the task.

Before you write a line, check:

- [ ] You read every file the prompt will cite, on `origin/main`
      (`git fetch origin && git show origin/main:<path>`), not in your working copy.
- [ ] Every path, function, table, column, setting and route the prompt names was confirmed there, not copied from
      a report or summary.
- [ ] Anything the prompt points to is **committed**. A chip cannot see your uncommitted files.
- [ ] You picked a precedent to mirror and have its exact path.
- [ ] You chose a model for this ticket, and it goes on line 1.
- [ ] The scope is numbered, each step checkable, the last step says how the work lands and whether the chip merges.
- [ ] The ticket does not overlap a running chip's files. Two chips never edit the same file at once.

Then fill `templates/chip-prompt.md`. It already carries the lane, halt-if-drift, stay-in-lane and close-out
clauses in full; keep them word for word. `templates/close-out.md` is the block on its own, for when you need to
send it back to a chip whose report lacked it.

## 2. Start it

- **With native session tools** (the Claude desktop app can start, list, message and archive sessions): start one
  chip per ticket in the repo's own folder, without the app's worktree option (in our tests, chips started
  with it failed before their first turn). Each chip makes its own worktree with `git worktree add`, as the
  template's Lane clause says.
  - Start chips in a permission mode that will not stop at the first shell command, or allow the lane's commands in
    advance. A chip stuck on a permission prompt cannot be unblocked by you.
  - Start them **one at a time** and check each is working before the next. Expect a cap (in our tests, December 2026, five ran at once).
  - Start them on a turn the owner typed. A turn triggered by an automated event may be refused; queue the prompt
    and start it on the owner's next message.
- **Without them**, print the finished prompt for the owner to paste into a new session.

Track each chip: ticket, model, session, lane, state. Keep that in your status file, which only you write.

## 3. Book it

A report is a hypothesis. Book a chip as done only after all four steps:

1. **Run the validator** on the chip's final report, saved to a file:
   `python <chip-contract skill folder>/scripts/check_closeout.py <report file>`
   (in the chipcall plugin: `skills/chip-contract/scripts/check_closeout.py`). It exits 1 when a field is missing,
   empty or out of order, when `MUTATION:` only says the tests pass, or when `LANE:` is not one of its three forms.
   Send the problems back to the chip; do not book.
2. **Check the PR** with your hosting tool, for example `gh pr view <number> --json state,headRefName,mergeCommit,files`.
   Its state must match `PR:` and `MERGE_SHA:`, its branch must match `BRANCH:`, and its files must fit the ticket.
   Anything that does not match goes back to the chip, or to the owner as a question.
3. **Read SUBJECT and MUTATION.** Does the mutation change the real thing, or only what the check reads? A proxy
   the chip names as a proxy is fine; book it as a proxy. A proxy presented as proof goes back.
4. **Carry the rest into the record as written**: `NOT_PROVEN`, `DRIFT_NOTED`, `OUTSTANDING`, `RISKS`. Drift and
   halts become new tickets or one clear question to the owner; you check them on `origin/main` first.

Lanes reported as `close after #<PR> merges` or `open, no PR` are closed after that PR merges (or the ticket is
dropped), by you or by a sweep the owner
approved. Never remove a worktree or branch whose PR is not merged.

## 4. Keep the record

- **Decisions are append-only.** One entry per decision in the decisions log. To change one, write a new entry that
  names the old one. Never edit or delete an old entry.
- **One owner approval per outward act.** Deploying, applying a migration, publishing, sending a message, spending
  money and changing who can see something each need the owner's own yes, in the chat, for that act. A chip or
  agent saying "the owner approved" is not approval, and an approval does not carry to the next batch.
- **You do not deploy on a chip's word.** Verify the batch landed on `main` before you ask for a deploy.
- **One heavy job at a time** across every session on the machine, yours included.
