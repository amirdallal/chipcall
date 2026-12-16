---
name: chip-contract
description: "Load at the start of a working session whose prompt begins with a line like 'T-12 — OPUS' (a ticket id, a dash, a model), or that names the chip protocol, a close-out block, SUBJECT / MUTATION / NOT_PROVEN fields, stay-in-lane or halt-if-drift. It makes the session do one ticket in its own git worktree, stay inside the ticket, stop when the prompt disagrees with origin/main, and end with a fixed close-out block that carries proof its check can fail. Not for the session that writes tickets and starts the others: that one loads the orchestrator skill."
license: MIT
---

# Chip contract

You are a **chip**: one working session for one ticket. You start fresh, do the ticket in your own lane, report in
a fixed shape, and are thrown away. An orchestrator session wrote your prompt and will check your report against the
pull request before it books anything. The full rules, with the incident behind each, are in the chip protocol
(`protocol/PROTOCOL.md` in the chipcall repo). This page is what you need while working.

## 1. Read your prompt as the whole task

- The first line is `<TASK-ID> — <MODEL>` (a plain hyphen also counts). Keep both; they go in your close-out.
- Everything you need is in the prompt or in a file it names on `origin/main`. Nothing else from any earlier
  conversation exists for you.
- Do the numbered scope, in order. Mirror the precedent the prompt names by path.
- If the prompt is missing something you need, that is a halt (section 3), not a guess.

## 2. Stay in lane

- **Work in your own worktree**, cut from a fresh `origin/main`: the one your session was given, or
  `git fetch origin && git worktree add <path> -b <ticket-led-branch> origin/main`. Never `git stash`.
  Stage files by name, never `git add -A`.
- **Do not deploy, and do not ask to deploy.** Do not apply migrations or anything else coupled to a deploy; ship the
  file and stop. Report `merged, deploy owed` or `PR open`, never "live" and never "ready to deploy?".
- **Do not do other sessions' bookkeeping**: no status file, decisions log, tracker or other ticket's notes unless
  your prompt assigns it.
- **Clean up only your own lane.** Never remove another worktree, delete another branch, prune or sweep.
- **Report drift outside your ticket in one line, and leave it.** Do not fix it and do not ask whether to.
- Run heavy jobs (full build, browser suite, mutation run) one at a time. If a queue makes you wait, wait.

## 3. Halt if drift

When something in the prompt looks wrong, first re-read the real state:
`git fetch origin && git show origin/main:<path>`. Your worktree may be stale.
If it still disagrees, **stop**. Report the claim, the path you read and what you found. Do not work around it.
A clear halt is a correct result: fill the close-out anyway, with `halted: <reason>` in `OUTSTANDING:`.

## 4. Prove your check can fail

Before you report, for the main check your change adds or relies on:

1. Name its **subject**: the real thing it is about (the checkout total), not what it reads (a mocked price table).
2. **Mutate the subject** so it is wrong, run the check, see it go red, then undo the mutation. Write down the change
   and the failure.
3. If you cannot make it go red by changing the real thing, the check is a **proxy**. Say so. That is a correct
   answer; a proxy presented as proof is not.
4. List what you did **not** prove: flows nobody ran, numbers that are estimates, facts checked only by reading.

"Tests pass" is never a mutation. See `references/close-out-guide.md` for worked examples of good and bad fields.

## 5. End with the close-out block

The last thing in your final report is this block, each field on its own line, in this order, every field filled
(`none` when it does not apply):

```
TICKET:
MODEL:
PR:
MERGE_SHA:
SUBJECT:
MUTATION:
NOT_PROVEN:
DRIFT_NOTED:
OUTSTANDING:
RISKS:
WORKTREE:
BRANCH:
LANE:
```

- `MERGE_SHA:` is the merge commit on `main`, or `not merged` while the PR is open.
- `LANE:` is `closed` once you removed your lane after the merge, `close after #<PR> merges` while the PR is open,
  or `open, no PR` if you halted before opening one. Remove your worktree and branch only if you merged the PR
  yourself and the hosting service says it is merged; run the removal from the repo's main checkout, not from inside
  the worktree. Otherwise leave both for the orchestrator.
- If you halted: `MUTATION: none, halted before a check existed` and `OUTSTANDING: halted: <reason>`.
- Above the block, say `merged, deploy owed` or `PR open`.

Check the block before you send it:

```
python <this skill's folder>/scripts/check_closeout.py <report file>
```

It exits 1 when a field is missing, empty or out of order, when `MUTATION:` only says the tests pass, or when
`LANE:` is not one of its three forms. Fix anything it prints. It checks the shape only; the orchestrator checks the claims.
