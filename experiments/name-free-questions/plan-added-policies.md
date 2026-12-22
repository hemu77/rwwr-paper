# Plan: two host policies that were missing from the comparison
Private hash-committed plan, written before any request of these two kinds. Date: 2026-12-22 (UTC).

## Why
A reader's review of the finished draft pointed out that the comparison lacks the obvious design: the model only chooses a field name and the host looks up the value. It also asked whether the field check repairs the case in which neither record has the field. The items are not fresh. All 140 confirmation pairs and 268 name-free pairs have been used before, and their results under other policies are known. This is an added comparison on used items, not a confirmation.

## Policies (name-free questions only)
- S, select then look up: the reader sees the question and the names of the fields that the current record contains, with units and in printed order, and no value, date or archive. It returns one listed name or NONE under a grammar. The host returns the value printed under that name in the current record, or UNKNOWN for NONE.
- B+P+F: both records shown, provenance check, then the field check of the name-free test.
- C+F: archive hidden, then the field check.
- Known already: B+P (both records, provenance check) and C+P (archive hidden, provenance check).
S and C+F do not see the archive, so whether the archive has the missing field cannot change them.

## Readers and scoring
Qwen3-4B (primary), Ministral 3 3B Instruct, Qwen3-8B, Qwen3-14B; same files, server and settings as before. Lenient reading for free-form replies. A pair passes when every answer over the views is correct.

## Planned contrasts (Qwen3-4B, 140 confirmation pairs, two-sided exact sign tests, Holm over three)
1. S versus C+P, five views.
2. B+P+F versus C+P, five views.
3. S versus B+P, four views.
95% intervals resample the seven template families, 10,000 draws; an exact sign-flip test over family net gains is reported beside each contrast. No direction is predicted.

## Also reported
The same for the other readers; the same policies over four views on the 268 name-free pairs; correct abstentions when the field is missing. All results are reported whatever their direction. Nothing changes after the hash. Failures of infrastructure resume by request identifier; a returned reply is never retried.
