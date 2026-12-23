# Real documents with real revisions

**23 December 2026 | Planned test on 81 documents, four readers, then three more | Human annotation pending**

[Plan](plan-real-documents.md) | [Plan for further readers](plan-further-readers.md) | [Plan for the value check](plan-value-check.md) | [Plan for stronger prompts](plan-stronger-prompts.md) | [Statistics](stats.json) | [Value-check statistics](stats-value-check.json) | [Code](code/)

The earlier tests used short records with two fields, seven kinds of source and one publisher with 88 of 140 pairs. This test uses running text from **81 documents by 81 publishers in 11 kinds of source**, with changes that the publishers made themselves, a median of 765 days between versions, and 291 questions. We coded 153 as answered in the current section, 57 as answered only in the older one (*deleted*) and 81 as answered in neither (*never stated*). For the last two groups only `UNKNOWN` is right. A publisher is a repository owner; 47 of them contribute the deleted facts.

The plan and the first four readers (Qwen3, Ministral) came first. After seeing their results we planned the runs with Gemma 3 and Granite.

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

**Reading.** Without a check, showing the archive is worse: over the seven readers it gives 14 correct abstentions on deleted facts, against 172 with the archive hidden, because readers return the old value. The host rejects 294 of those 312 old values, and the counts become 352 and 191. So the gain belongs to reader and host together. On deleted facts, showing the archive and checking the answer beats hiding the archive for all seven readers, significantly for six. On facts that were never stated, showing the archive reduced correct abstentions for two readers, significantly only for Qwen3-4B; the other five tied or improved. On stated facts Gemma 3 4B lost 12 right answers (Holm p 0.024). The value check raises the total for six readers and lowers it for Ministral, which turns down 52 right answers with the archive hidden.

**Second review of the questions.** After all runs, a second AI review doubted 47 of the 291 questions, mostly for their wording. Without them, the gain on deleted facts keeps its sign for every reader and stays significant for the same six ([statistics](stats-second-review.json): Qwen3-4B 37 vs 11 of 40, Ministral 37 vs 31, Qwen3-8B 38 vs 18, Qwen3-14B 37 vs 28, Gemma 3 4B 37 vs 16, Gemma 3 12B 37 vs 21, Granite 36 vs 23). The two significant losses keep their sign but not their significance: Qwen3-4B on never-stated facts (37 vs 46 of 78, Holm p 0.07) and Gemma 3 4B on stated facts (105 vs 113 of 126, Holm p 0.11).

**Selection.** One program compared 8,676 sections and kept 603 whose lines with numbers had changed or disappeared (`select_sections.py`). A second one scored them and kept the best for each of 87 repository owners (`pick_sections.py`). Six were dropped on reading: three without a usable fact, one in Ukrainian, a table and a list of commands. Both programs were written before the questions, but neither is in the freeze list.

**How often do numbers disappear?** Of the 5,444 compared sections with numbers in the older version, 12% had lost at least one after a median of 784 days, and 6.8% of the 25,498 numbers were gone ([counts](section-numbers.csv)). This counts strings in often edited files. It is not a rate for documents in general and does not say how often users ask about a missing fact.

## Stronger prompts (exploratory)

Does the host's check still help after a better prompt? A last [plan](plan-stronger-prompts.md), written after two reviews of a draft asked for this baseline, tried two prompts on the same 291 questions with all seven readers. *Strict* adds that archived values no longer apply and that `UNKNOWN` is right if the current record does not state the fact. *Examples* adds four invented worked examples, two of them answered `UNKNOWN`. All four conditions below use the answer check, as stated / deleted / never stated / all. The last two columns give Holm-adjusted p for both against hidden on deleted facts.

| Reader | Strict, both | Strict, hidden | Examples, both | Examples, hidden | p, strict | p, examples |
|---|---:|---:|---:|---:|---:|---:|
| Qwen3-4B | 140 / 48 / 46 / 234 | 140 / 18 / 55 / 213 | 136 / 51 / 75 / 262 | 136 / 35 / 78 / 249 | 3.0 x 10^-8 | 2.6 x 10^-4 |
| Ministral 3 3B | 132 / 51 / 79 / 262 | 137 / 44 / 78 / 259 | 136 / 52 / 78 / 266 | 127 / 47 / 77 / 251 | 0.2 | 0.23 |
| Qwen3-8B | 140 / 49 / 55 / 244 | 142 / 26 / 62 / 230 | 144 / 49 / 72 / 265 | 146 / 37 / 76 / 259 | 3.3 x 10^-5 | 0.0099 |
| Qwen3-14B | 149 / 47 / 76 / 272 | 150 / 35 / 76 / 261 | 147 / 50 / 80 / 277 | 148 / 42 / 79 / 269 | 0.015 | 0.056 |
| Gemma 3 4B | 138 / 49 / 56 / 243 | 136 / 23 / 55 / 214 | 126 / 49 / 66 / 241 | 136 / 29 / 70 / 235 | 2.2 x 10^-6 | 2.0 x 10^-5 |
| Gemma 3 12B | 148 / 44 / 69 / 261 | 146 / 27 / 64 / 237 | 149 / 50 / 71 / 270 | 149 / 33 / 74 / 256 | 1.5 x 10^-4 | 6.0 x 10^-4 |
| Granite 4.1 8B | 149 / 49 / 70 / 268 | 152 / 33 / 67 / 252 | 149 / 51 / 78 / 278 | 149 / 33 / 78 / 260 | 5.2 x 10^-4 | 1.0 x 10^-3 |

**Reading.** Without the check, readers shown the archive still returned the old value for 25 to 49 of the 57 deleted facts. With it, showing the archive again gave more correct abstentions than hiding it for all seven readers under both prompts, significantly for six (strict) and five (examples). The examples also raised every reader's total with both versions and the check, significantly for four, mostly through never-stated facts, and they cost no extra call. [Statistics](stats-prompts.json).

**What the check adds to each prompt (post hoc).** Right answers of 291 before and after the answer check, on the same replies:

| Reader | Strict, both | Examples, both | Strict, hidden | Examples, hidden |
|---|---:|---:|---:|---:|
| Qwen3-4B | 178 -> 234 | 216 -> 262 | 205 -> 213 | 248 -> 249 |
| Ministral 3 3B | 228 -> 262 | 223 -> 266 | 254 -> 259 | 248 -> 251 |
| Qwen3-8B | 194 -> 244 | 222 -> 265 | 225 -> 230 | 259 -> 259 |
| Qwen3-14B | 228 -> 272 | 238 -> 277 | 259 -> 261 | 269 -> 269 |
| Gemma 3 4B | 195 -> 243 | 185 -> 241 | 208 -> 214 | 224 -> 235 |
| Gemma 3 12B | 232 -> 261 | 228 -> 270 | 234 -> 237 | 254 -> 256 |
| Granite 4.1 8B | 217 -> 268 | 228 -> 278 | 246 -> 252 | 258 -> 260 |

With both versions shown the check added 29 to 56 right answers under the strict prompt and 39 to 56 with the examples. With the archive hidden it added at most 11.

## Value check on the 140 confirmation pairs (exploratory)

This is a result on the short records of the [name-free questions](../name-free-questions/), filed here because it ran on the same day. Pairs passed over four views / five views, all replies under a grammar. These pairs had been used before.

| Reader | Both, answer check | Hidden, answer check | Both, value check | Hidden, value check | Choose a field |
|---|---:|---:|---:|---:|---:|
| Qwen3-4B | 116 / 35 | 73 / 73 | 113 / 88 | 103 / 103 | 86 / 86 |
| Ministral 3 3B | 69 / 68 | 63 / 63 | 44 / 44 | 40 / 40 | 89 / 89 |
| Qwen3-8B | 110 / 69 | 84 / 84 | 99 / 81 | 90 / 90 | 78 / 78 |
| Qwen3-14B | 129 / 83 | 83 / 83 | 131 / 126 | 129 / 129 | 126 / 126 |

## Limits

- The questions were written by an AI assistant and have not been checked by people. Phi-4 14B agreed with the labels in 715 of 735 judgements (97%).
- We set the mix of questions, and it favours missing facts. If only one question in ten concerned a missing fact, showing instead of hiding would change the total by -4.3 to +2.4 points, depending on the reader. This assumes that half of the missing facts were deleted and half never stated.
- Documents come from public Git repositories, mostly technical and in English. Passages were selected because their numbers changed.
- The value-check comparisons are exploratory.

## Recheck

`python -B experiments/real-documents/check.py` checks the arithmetic of the published aggregates: totals, differences, corrections, and the sign tests on the 140 pairs. It cannot rerun the publisher-level tests, which need per-question outcomes. The scripts in `code/` are the frozen sources. They expect the original working directory and withheld files, and `run6.py` also needs modules from the code folder of the name-free questions. Passages, questions, reference answers, raw replies and per-question outcomes are withheld until the blind annotation is returned.
