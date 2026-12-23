# Real documents with real revisions

**23 December 2026 | Planned test on 81 documents, seven readers | Human annotation pending**

[Plan](plan-real-documents.md) | [Plan for further readers](plan-further-readers.md) | [Plan for the value check](plan-value-check.md) | [Statistics](stats.json) | [Value-check statistics](stats-value-check.json) | [Code](code/)

The earlier tests used short records with two fields, seven kinds of source and one publisher with 88 of 140 pairs. This test uses running text from **81 documents by 81 publishers in 11 kinds of source**, with changes that the publishers made themselves, a median of 765 days between versions, and 291 questions: 153 on facts the current version states, 57 on facts the publisher has since deleted, and 81 on facts neither version states. For the last two groups only `UNKNOWN` is right.

*Answer check:* the host drops an answer that the current text does not print. *Value check:* the same reader is asked whether the current text states its answer, and the host drops the answer unless it says yes.

Right answers, given as stated (of 153) / deleted (57) / never stated (81) / all (291):

| Reader | Both versions, answer check | Archive hidden, answer check | Both versions, value check | Archive hidden, value check |
|---|---:|---:|---:|---:|
| Qwen3-4B | 136 / 49 / 37 / 222 | 142 / 14 / 47 / 203 | 115 / 57 / 81 / 253 | 120 / 56 / 81 / 257 |
| Ministral 3 3B | 130 / 52 / 78 / 260 | 136 / 43 / 77 / 256 | 77 / 56 / 81 / 214 | 84 / 55 / 81 / 220 |
| Qwen3-8B | 137 / 52 / 53 / 242 | 142 / 23 / 60 / 225 | 133 / 57 / 81 / 271 | 136 / 54 / 81 / 271 |
| Qwen3-14B | 149 / 50 / 76 / 275 | 150 / 35 / 76 / 261 | 149 / 55 / 80 / 284 | 150 / 53 / 81 / 284 |
| Gemma 3 4B | 124 / 49 / 59 / 232 | 136 / 22 / 52 / 210 | 118 / 54 / 76 / 248 | 128 / 42 / 75 / 245 |
| Gemma 3 12B | 147 / 50 / 58 / 255 | 147 / 25 / 54 / 226 | 144 / 55 / 79 / 278 | 144 / 52 / 78 / 274 |
| Granite 4.1 8B | 150 / 50 / 67 / 267 | 151 / 29 / 67 / 247 | 146 / 55 / 81 / 282 | 146 / 50 / 81 / 277 |

Planned contrast on deleted facts, both versions against archive hidden, each with the answer check. Sign-flip test over the 81 publishers, Holm-adjusted over three contrasts per reader:

| Reader | Correct abstentions of 57 | Points [95% interval] | Holm p |
|---|---:|---:|---:|
| Qwen3-4B | 49 vs 14 | +61.4 [47.5, 74.5] | 1.4 x 10^-9 |
| Ministral 3 3B | 52 vs 43 | +15.8 [3.4, 29.5] | 0.14 |
| Qwen3-8B | 52 vs 23 | +50.9 [35.0, 66.1] | 1.1 x 10^-6 |
| Qwen3-14B | 50 vs 35 | +26.3 [13.6, 39.3] | 0.0022 |
| Gemma 3 4B | 49 vs 22 | +47.4 [32.8, 62.3] | 1.2 x 10^-6 |
| Gemma 3 12B | 50 vs 25 | +43.9 [28.8, 59.3] | 7.9 x 10^-6 |
| Granite 4.1 8B | 50 vs 29 | +36.8 [22.8, 51.7] | 5.7 x 10^-5 |

**Reading.** On deleted facts, showing the archive and checking the answer beats hiding the archive for all seven readers, significantly for six. On facts that were never stated, only Qwen3-4B does significantly worse with the archive shown. The value check raises the total for six readers and lowers it for Ministral, which turns down 52 right answers.

**How common is it?** Over all 8,676 sections compared, 12% of those with numbers had lost at least one about two years later, and 6.8% of the 25,498 numbers were gone ([counts](section-numbers.csv)). The files are the most often revised ones, so this is not a rate for documents in general.

## Value check on the 140 confirmation pairs (exploratory)

Pairs passed over four views / five views, all replies under a grammar. These pairs had been used before.

| Reader | Both, answer check | Hidden, answer check | Both, value check | Hidden, value check | Choose a field |
|---|---:|---:|---:|---:|---:|
| Qwen3-4B | 116 / 35 | 73 / 73 | 113 / 88 | 103 / 103 | 86 / 86 |
| Ministral 3 3B | 69 / 68 | 63 / 63 | 44 / 44 | 40 / 40 | 89 / 89 |
| Qwen3-8B | 110 / 69 | 84 / 84 | 99 / 81 | 90 / 90 | 78 / 78 |
| Qwen3-14B | 129 / 83 | 83 / 83 | 131 / 126 | 129 / 129 | 126 / 126 |

## Limits

- The questions were written by an AI assistant and have not been checked by people. Phi-4 14B agreed with the labels in 715 of 735 judgements (97%).
- We set the mix of questions, and it favours missing facts. If only one question in ten concerned a missing fact, showing instead of hiding would change the total by -4.3 to +2.4 points, depending on the reader.
- Documents come from public Git repositories, mostly technical and in English. Passages were selected because their numbers changed.
- The value-check comparisons are exploratory.

## Recheck

`python -B experiments/real-documents/check.py` recomputes totals, contrasts and corrections from the published statistics. Passages, questions, reference answers, raw replies and per-question outcomes are withheld until the blind annotation is returned.
