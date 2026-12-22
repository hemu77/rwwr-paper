# Questions that do not name the field, and a check on the answer

**22 December 2026 | Two preregistered follow-ups | Human annotation pending**

If you are completing a blind worksheet, please return it before reading these results.

The [paired-question test](../paired-questions/) had a gap: its questions quoted the field name, so a simple name lookup solved every item. These two tests close that gap and then ask a practical question. Should a host hide the old record from the model, or show it and check the answer?

[All statistics](stats.json) | [Plan 1](plan-name-free.md) | [Plan 2](plan-confirmation.md) | [Code](code/) | [Check the arithmetic](check.py)

## Test 1: name-free questions, 268 pairs

A question now describes a field without using its name. "How many babies arrive annually for every thousand residents of Belize?" stands for *birth rate*. 159 pairs reuse the records of the paired-question test and 109 come from seven new kinds of source. Cells count pairs with all eight answers right over four views.

| Reader (Q4) | Named question, archive hidden | Name-free, both records | Name-free, archive hidden | Archive hidden + field check |
|---|---:|---:|---:|---:|
| Qwen3-4B | 157 | 7 | 48 | 101 |
| Ministral 3 3B | 135 | 29 | 70 | 26 |
| Qwen3-8B | 166 | 11 | 64 | 110 |
| Qwen3-14B | 141 | 41 | 87 | 145 |

The four planned contrasts for the primary reader, Qwen3-4B:

| Contrast | Pairs | Gains / losses | Points [95% interval] | Holm p |
|---|---:|---:|---:|---:|
| Hide the archive | 48 vs 7 | +43 / -2 | +15.3 [3.7, 34.0] | 1.2 x 10^-10 |
| Add the field check | 101 vs 48 | +59 / -6 | +19.8 [5.0, 44.6] | 1.5 x 10^-11 |
| Show the status label (original view) | 178 vs 129 | +58 / -9 | +18.3 [8.5, 32.3] | 6.8 x 10^-10 |
| Name-free instead of named | 48 vs 157 | +5 / -114 | -40.7 [-60.0, -22.2] | 2.3 x 10^-27 |

The **field check** asks the same reader whether the field it quoted from fits the question. It helped the three Qwen3 readers and hurt Ministral, which rejected the right field in 254 of 536 judgements.

## Test 2: hide the old record, or show it and check? 140 fresh pairs

The **provenance check** rejects any answer that the current record does not print. It needs no model call. An unplanned look at test 1 suggested that showing both records with this check beats hiding the archive, so we wrote a new plan and tested it on fresh pairs. A fifth view removes the field from *both* records.

Name-free questions, provenance check always on:

| Reader (Q4) | Both records, 4 views | Archive hidden, 4 views | Both records, 5 views | Archive hidden, 5 views | Agreement rule, 4 / 5 views |
|---|---:|---:|---:|---:|---:|
| Qwen3-4B | 116 | 81 | 36 | 81 | 109 / 78 |
| Ministral 3 3B | 47 | 45 | 16 | 45 | 30 / 12 |
| Qwen3-8B | 111 | 83 | 68 | 83 | 98 / 78 |
| Qwen3-14B | 129 | 106 | 100 | 106 | 128 / 112 |

Named questions:

| Reader (Q4) | Both records, 4 views | Archive hidden, 4 views | Both records, 5 views | Archive hidden, 5 views | Agreement rule, 4 / 5 views |
|---|---:|---:|---:|---:|---:|
| Qwen3-4B | 136 | 105 | 54 | 105 | 136 / 104 |
| Ministral 3 3B | 53 | 48 | 12 | 48 | 26 / 14 |
| Qwen3-8B | 123 | 109 | 63 | 109 | 123 / 105 |
| Qwen3-14B | 137 | 116 | 87 | 116 | 138 / 117 |

The three planned contrasts for Qwen3-4B:

| Contrast | Pairs | Gains / losses | Points [95% interval] | Holm p |
|---|---:|---:|---:|---:|
| Both records vs archive hidden, name-free, 4 views | 116 vs 81 | +39 / -4 | +25.0 [2.8, 52.0] | 3.1 x 10^-8 |
| The same, named | 136 vs 105 | +32 / -1 | +22.1 [5.9, 38.9] | 1.6 x 10^-8 |
| Abstains when the archive has the missing field vs when neither record has it | 137 vs 46 | +91 / -0 | +65.0 [52.1, 79.5] | 2.4 x 10^-27 |

**Reading.** The old record acts as a decoy. When a field was removed, a reader that sees the archive returns the old value, and the host can reject it. Without the archive the reader often returns a different current field, which the host cannot recognise as wrong. The same setup is worse when neither record ever had the field, so it is not a general fix. The gain appeared for the three Qwen3 readers and not for Ministral. The **agreement rule** reads both ways and keeps only matching answers. It was defined after the Qwen3-4B results of test 2 were known, before it was computed, and no fresh data have tested it.

## Limits

- Both plans were written with knowledge of earlier results. They are hash-committed private plans, not public registrations.
- The questions were written by an AI assistant and have not been checked by people. A language model (Phi-4 14B) agreed with 846 of 1,072 question and field pairings in test 1 (79%) and 528 of 560 in test 2 (94%).
- Archived and current values never coincide in these items, which favours the provenance check. The share of removed fields is set by the design.
- "Which release" wordings led readers to drop the caret in npm versions. Ignoring it changes no conclusion of test 1.
- Intervals resample template families (15 and 7). The sign tests treat pairs as independent.
- Scoring here is the lenient reading, fixed in advance. Strict scores are in `stats.json`.

## What is public

Plans, hash lists, request builder, runner, both scorers and aggregate statistics. Item files, question wordings (beyond the one example above), raw replies and the worksheet are withheld until the blind annotation is returned; `freeze-*.sha256` commits to them. Run `python -B check.py` here to recheck the counts, exact tests, Holm corrections and plan hashes. It does not regrade any reply.
