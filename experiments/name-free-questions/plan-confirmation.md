# Preregistration: hide the archived record, or show it and check the answer?
Private hash-committed plan, written before any request on these 140 pairs. Date: 2026-12-22 (UTC).

## Why
After the name-free test was scored, an unplanned analysis suggested that showing both records and then rejecting any answer not printed in the current record beats hiding the archived record. The idea: when the current record lacks a field, a reader that sees the archive tends to return that field's archived value, which the host can recognise; a reader that cannot see it tends to return another current field, which the host cannot. That analysis was post hoc. This test asks whether it holds on fresh pairs.

## Items
140 new pairs in seven template families: country demographic, economic, communications and public-finance profiles, infectious-disease reports, Rust crate contents, npm package contents. No pair repeats an earlier entity within the same kind of data. Selection rules, prompts, wording rules and the word-overlap gate are those of the name-free test. As before, archived and current values never coincide by construction, which favours the check.
Five views: original, current changed, archive changed, field removed from the current record (the archive still has it), and field removed from both records.

## Conditions
Question wording (name-free, named) by records shown (010 both, 110 current only). Status labels shown. No grammar.
Provenance check: the host keeps an answer only if it equals a value printed in the current record; otherwise the answer becomes UNKNOWN. It is applied to both record conditions and makes no model call.

## Readers and scoring
Qwen3-4B (primary), Ministral 3 3B Instruct, Qwen3-8B, Qwen3-14B; same files, server and settings as the name-free test. Lenient reading as fixed there; strict scoring beside it. A pair passes when all answers over the four original views are correct.

## Primary family (Qwen3-4B, two-sided exact sign tests on pairs, Holm-corrected over three)
1. Name-free, all four views: both records + check versus current only + check. Expected: the first is higher.
2. Named, the same contrast. Expected: the first is higher.
3. Name-free, both records + check, the question about the removed field: correct abstention when the archive still has the field versus when neither record has it. Expected: the first is higher, that is, the benefit depends on the archive containing the missing field.
95% intervals resample the seven template families, 10,000 draws.

## Secondary
The same for the other readers; passes over all five views; each arm with and without the check; strict scoring. The name-free test suggested no benefit for Ministral with name-free questions.

## Rules
All results are reported whatever their direction. Nothing changes after the hash. Failures of infrastructure resume by request identifier; a returned reply is never retried.
