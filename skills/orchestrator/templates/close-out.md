# Close-out block

The close-out block on its own. The chip fills every field, each on its own line, in this order, and nothing
follows the block.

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
LANE: closed | close after #<PR> merges | open, no PR
```

SUBJECT names the real thing your main check is about, not what it reads. MUTATION is the change to that real thing
which turned the check red, and the failure you saw (for a count, a planted record that moved it). "Tests pass" is
never a mutation. If you could not produce one, write that the check is a proxy and what it does prove: that is a
correct answer. NOT_PROVEN is every flow nobody ran, every number that is an estimate, and every fact checked only
by reading. Every field gets a value; write `none` when one does not apply.
