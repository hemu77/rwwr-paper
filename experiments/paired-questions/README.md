# Paired questions on revision records

**21 December 2026 · Follow-up study · Human annotation pending**

If you are completing a blind worksheet, please return it before reading these results.

Hiding the archive raised Qwen3-4B's strict pass count from **0/160 to 42/160**. Every gain required a correct abstention when a field was missing. On unchanged records alone, both answers were already correct in 156/160 cases with the archive visible and 160/160 without it.

[All nine results and error counts](PQ_SUMMARY.md) · [Table](pq-table.tex) · [LaTeX macros](pq-facts.tex) · [Figure data](figure-data.csv) · [Aggregate statistics](stats.json)

## What changed from the original study

The earlier question-blind rule passed 132 of 133 lineages. That failed shortcut check remains part of the original audit. This follow-up used 160 new record sets, each with two questions requiring different answers from the same ordered records. Keep the two populations and their denominators separate.

The new sample spans 17 publisher or project groups and eight field templates. It includes 116 software registry pairs and 44 estimates or forecasts. Twenty additional development pairs stayed outside the analysis. The protocol and inputs were locked privately before inference. No public registration timestamp is claimed.

Both questions had to pass on the original records, a current edit, an archive edit and a removal that left the other field intact. A strict pass required all eight exact answers in the requested JSON format. Both fixed question-blind rules scored 0/160 strict pairs and 0/640 views. A single answer shared between two distinct references necessarily fails. A post hoc lookup using only the quoted field name matched all 1,280 references. This limits the inference to field selection and abstention.

## Interpreting the comparison

The primary comparison held the Q4 reader and quoted-answer instruction fixed. Arm `010` exposed both records and `110` showed only the current record. The observed difference was **+26.25 percentage points**, with 42 gains, zero losses and 118 ties. The two-sided exact sign test gave p = 4.55 × 10⁻¹³. The 95% interval was [9.6, 46.8] points when resampling templates and [11.9, 43.5] when resampling publishers. The sign test assumes independent discordances. Shared sources and eight template families limit generalization.

With both records visible, Qwen3-4B gave the archived value on 154 of 160 missing targets. With the archive hidden, it gave 42 valid abstentions, 33 bare `UNKNOWN` replies outside JSON and 85 valid but wrong answers. Its filtered original and archive-edit requests were identical and ran separately, making that comparison a consistency check.

Arm `111` added a JSON grammar. All 31 newly passing Qwen3-4B pairs had previously produced bare `UNKNOWN`, and one previously passing pair failed. Markdown fences invalidated every ordinary Ministral response in 010 and 110. Scores therefore reflect formatting as well as answer selection. The six secondary tests compare each other reader with Qwen3-4B within each arm and use Holm adjustment. In 110 the 8B reader improved on strict pass counts, but its template interval for the difference included zero.

## Manuscript integration

Keep the follow-up separate from the original Results. Copy `pq-facts.tex` and `pq-table.tex` beside the manuscript root. The table uses `booktabs` and a two-column float. Load `\input{pq-facts.tex}` in the preamble, then use this text and table in the results section.

```tex
In a follow-up whose plan was privately hashed before inference, we asked two questions with
different answers about the same ordered records in each of four views.
A pair passed only if all \PQQuestionsPerStrictPair{} replies were exact,
including a valid abstention on the removed field. Both question-blind
rules passed zero of \PQPairs{} pairs. With Qwen3-4B at Q4, withholding
the archive raised strict passes from
\PQFourBZeroOneZeroStrictPassed/\PQPairs{} to
\PQFourBOneOneZeroStrictPassed/\PQPairs{}
(\PQPrimaryEffect{} percentage points, 95\% template-family bootstrap
interval [\PQPrimaryLower, \PQPrimaryUpper], two-sided exact sign test
$p=\PQPrimaryPValue$). Every gain required a correct abstention.
On the original view alone, passes rose from
\PQFourBZeroOneZeroOriginalPassed/\PQPairs{} to
\PQFourBOneOneZeroOriginalPassed/\PQPairs{}.
A post hoc rule matching the field name in the question recovered every
reference, limiting the claim to question-dependent field lookup.
\input{pq-table.tex}
```

The one-decimal effect macro rounds 26.25 to 26.2. Use `\ref{tab:paired-question-results}` for the table. Keep the original timeout and failed shortcut check in the paper. The 8B extension used Q4 on server GPUs. Laptop fit remains unmeasured.

## Public evidence

The [summary](PQ_SUMMARY.md) reports deviations, repeats, label checks and failure categories. The CSV contains 45 cell estimates and seven contrasts. Rates are fractions. Multiply differences by 100 for percentage points. Each CSV pointer and macro receipt refers to the adjacent aggregate `stats.json`. The root reproduction program covers the earlier study. These aggregates allow numerical checks of the follow-up, while independent regrading requires withheld inputs and replies.

This directory contains no worksheet, answer key, source excerpts, individual predictions or raw run logs. The paper reading edition is unchanged.
