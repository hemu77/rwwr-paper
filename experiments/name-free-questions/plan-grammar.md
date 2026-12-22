# Plan: the same grammar for the free-form policies
Private hash-committed plan, written before any request of this kind. Date: 2026-12-22 (UTC).

## Why
A second reading of the finished draft noted that the reader that chooses a field answers under a grammar, while the readers that copy a value do not. Ministral 3 3B often returns malformed replies without a grammar. The comparison between these policies may therefore mix format with content. The 140 confirmation pairs have been used before and their results under the other policies are known, so this is an added comparison on used items, not a confirmation.

## Requests
Name-free questions of the 140 confirmation pairs, five views, two arms: both records shown (011) and archive hidden (111). Prompts, records and settings are unchanged; the only change is the JSON grammar of the paired-question test (one string field, answer). Readers: Qwen3-4B (primary), Ministral 3 3B Instruct, Qwen3-8B, Qwen3-14B.

## Scoring
Exact scoring with the answer check. A pair passes when every answer over the views is correct.

## Planned contrasts, for each reader, exact two-sided sign tests, Holm over three
1. Choose a field versus archive hidden + grammar, both with the answer check where it applies, five views.
2. Both records + grammar versus archive hidden + grammar, answer check, four views.
3. The same as 2 over five views.
95% intervals resample the seven template families (10,000 draws); an exact sign-flip test over family net gains is reported beside each contrast. No direction is predicted.

## Also reported
Both arms with the field check added, using the judgements already collected; malformed replies. All results are reported whatever their direction. Nothing changes after the hash. Failures of infrastructure resume by request identifier; a returned reply is never retried.
