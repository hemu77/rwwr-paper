# What the read-only verifier checks

The original host used the product’s session-scoped receipt store (private module: `process_exit.py`). That integration is not part of the independently redistributable experiment code. The policy below is explanatory pseudocode; it does not launch a command:

```text
select receipts for the named session, invocation and program
if no eligible recorded terminal status: UNKNOWN
if genuine terminal statuses for that attempt conflict: UNKNOWN
otherwise return YES for a verified zero exit, NO for a verified nonzero exit
```

Never substitute a previous attempt’s return code for a retry. A verified zero exit is not a witness that a desktop action achieved its intended effect. See the frozen host and reader counts in [the public results](../../results/frozen/stats.public.json).
