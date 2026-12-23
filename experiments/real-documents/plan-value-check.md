# Plan: the value check on the confirmation pairs
Private hash-committed plan, written before any request of this kind. Date: 2026-12-23 (UTC).

## Why
In the real-document test (plan 5) a second question to the same reader, whether the current passage states that its own answer is the answer, removed most wrong answers on missing facts for the Qwen3 readers and cost Ministral many right answers. That comparison was exploratory. Here the same check is applied to the 140 confirmation pairs, whose results under the other policies are known. This is an added comparison on used items, not a confirmation.

## Requests
The saved grammar replies of plan 4 (name-free questions, five views, both records or current record only) are kept. For each reply that equals a value printed in the current record, the same reader gets the value-check prompt of plan 5 unchanged, with the name-free question, the reply as proposed value and the text of the current record as passage, under the YES/NO grammar. If it does not say YES, the host returns UNKNOWN. Readers as before.

## Scoring
Exact, as in plan 4. A pair passes when every answer over the views is right.

## Planned contrasts, for each reader, exact two-sided sign tests, Holm over three
1. Hidden, value check versus hidden, answer check: five views.
2. Hidden, value check versus both, answer check: four views.
3. Hidden, value check versus choose a field: five views.
95% intervals resample the seven template families (10,000 draws); the exact sign-flip test over families is reported beside each. No direction is predicted.

## Also reported
Both records with the value check. All results are reported whatever their direction. Nothing changes after the hash. Infrastructure failures resume by request identifier; a returned reply is never retried.
