# Chip prompt template

Fill every `<bracketed>` part. Copy everything else as it is. Delete this heading and the note below it.
Note: if the ticket is long, commit it as a file on `origin/main` and make the prompt point to it; the clauses
from "Stay in lane" down still go in the prompt itself.

---

```
<TASK-ID> — <MODEL>

<One paragraph: what this ticket changes and why, in the owner's words.>

Load the chip-contract skill first if it is installed.

Lane: before reading or editing anything, work in your own git worktree cut from a fresh origin/main: the
worktree this session was given, or `git fetch origin && git worktree add <path> -b <ticket-id-slug> origin/main`.
Do every step inside it. Never `git stash`. Stage files by name, never `git add -A`.

Ground truth (verified <date> on origin/main):
- <claim> (<path read>)
- <claim> (<path read>)
- <claim> (<path read>)

Scope:
1. <concrete, checkable step>
2. <concrete, checkable step>
3. <how it lands: commit, open a PR against main, and whether you may merge>

Precedent to mirror: <path of the existing file to copy the shape of>

Halt if drift: before concluding that anything in this prompt is wrong, re-verify on origin/main with
`git fetch origin && git show origin/main:<path>`; your worktree may be stale. If it still disagrees, stop and
report the claim, the path and what you found. Do not work around it. A clear halt is a correct result.

Stay in lane:
- Do not deploy, and do not ask to deploy. Do not apply migrations or anything coupled to a deploy; ship the file
  and stop. Report "merged, deploy owed" or "PR open", never "live" and never "ready to deploy?".
- Do not do other sessions' bookkeeping: no status file, decisions log, tracker or other ticket's notes unless
  this prompt assigns it.
- Clean up your own worktree and branch and nothing else: only if you merged the PR yourself, and from the repo's
  main checkout, not from inside the worktree. Otherwise leave both. Never remove another worktree, delete another
  branch, prune or sweep.
- If you find drift outside this ticket, report it in one line. Do not fix it and do not ask whether to.
- Run heavy jobs (full build, browser suite, mutation run) one at a time.

Close-out: end your final report with each of these on its own line, in this order, every field filled (`none`
when it does not apply). Nothing follows the block. If you halted, write
`MUTATION: none, halted before a check existed` and `OUTSTANDING: halted: <reason>`.
Before you send it, save the report to a file and run the check the orchestrator will run on it:
`python <kit>/skills/chip-contract/scripts/check_closeout.py <report file>`. Exit 0 means the block is complete;
fix whatever it names and run it again.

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
LANE: closed | close after #<PR> merges | open, no PR

SUBJECT names the real thing your main check is about, not what it reads. MUTATION is the change to that real
thing which turned the check red, and the failure you saw. "Tests pass" is never a mutation. If you could not
produce one, write that the check is a proxy and what it does prove: that is a correct answer. NOT_PROVEN is every
flow nobody ran, every number that is an estimate, and every fact checked only by reading.
```
