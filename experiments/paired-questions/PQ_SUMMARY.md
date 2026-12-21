# Paired questions on revision records

**Filtering helped Qwen3-4B abstain on missing fields.** It passed 0/160 pairs with both records and 42/160 with the current record alone (+26.25 percentage points, 95% template interval [9.6, 46.8], publisher interval [11.9, 43.5]). Every gain required a correct abstention. On the original view alone, it went from 156/160 to 160/160. The two-sided exact sign test on all views had 42 gains, 0 losses and 118 ties (p = 4.547e-13).

The blind difference rule and first-current rule each passed **0/160** lineages and **0/640** view pairs, below the 2% ceiling. One question-free answer cannot match two different targets. A post-lock check recovered all 1,280 references by matching quoted field names. This tests question-dependent lookup. It cannot establish semantic understanding.

| Reader | Arm | All views | % [95% CI] | Orig | Swap | U | F | A | M | T |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Qwen3-4B | 010 | 0/160 | 0.0 [0.0, 0.0] | 156 | 0 / 0 | 160 | 0 | 162 | 0 | 0 |
| Qwen3-4B | 110 | 42/160 | 26.2 [9.6, 46.8] | 160 | 0 / 42 | 85 | 0 | 0 | 33 | 0 |
| Qwen3-4B | 111 | 72/160 | 45.0 [16.5, 85.7] | 160 | 0 / 73 | 88 | 0 | 0 | 0 | 0 |
| Ministral 3 3B | 010 | 0/160 | 0.0 [0.0, 0.0] | 0 | 0 / 0 | 0 | 0 | 0 | 1280 | 0 |
| Ministral 3 3B | 110 | 0/160 | 0.0 [0.0, 0.0] | 0 | 0 / 0 | 0 | 0 | 0 | 1280 | 0 |
| Ministral 3 3B | 111 | 105/160 | 65.6 [52.0, 80.3] | 142 | 0 / 103 | 32 | 55 | 0 | 0 | 0 |
| Qwen3-8B | 010 | 0/160 | 0.0 [0.0, 0.0] | 131 | 0 / 0 | 160 | 0 | 172 | 0 | 0 |
| Qwen3-8B | 110 | 80/160 | 50.0 [7.0, 89.9] | 135 | 0 / 79 | 80 | 0 | 0 | 0 | 0 |
| Qwen3-8B | 111 | 80/160 | 50.0 [7.0, 89.9] | 136 | 0 / 79 | 80 | 0 | 0 | 0 | 0 |

**Scoring.** A strict pass requires 8/8 exact answers across original, current edit, archive edit and removal. Orig requires 2/2 on the original. Each pair column is out of 160. Arm 010 shows both records, 110 shows current only, and 111 adds a JSON grammar to 110. Swap reports all-view passes against the original / displayed question. Omission gave 0/160 in every cell by design.

**Errors.** U counts valid non-UNKNOWN replies on 160 absent targets. F counts false refusals on 1,120 supported targets. A counts wrong strings found only in the archive, M malformed replies and T truncated or missing replies, each per 1,280 requests. Categories may overlap.

**Formatting.** All 33 malformed Qwen3-4B replies in 110 were bare UNKNOWN. All 31 new passes in 111 came from this group, with one other pass lost. Markdown fences invalidated all 2,560 normal Ministral replies in 010 and 110.

**Uncertainty.** The 95% intervals resample eight whole template families 10,000 times. Zero-width intervals reflect observed zeros. The sample includes 17 publisher groups and 44 non-registry pairs. The sign test treats discordances as independent. Holm p-values versus Qwen3-4B in arm order were 1, 2.728e-12, 0.0003507 for Ministral and 1, 6.072e-06, 0.6015 for Qwen3-8B.

**Checks.** On 30 pairs in 110, each of 240 prompts ran four times. In reader order, valid parsed replies agreed all four times for 235, 0, 238 prompts. Raw counts were 228, 197, 221. Phi-4 agreed on 1,264/1,275 unique checks (1,269/1,280 bindings) and 59/60 controls. Labels stayed fixed. Human review is pending.

**Scope and deviations.** A private pre-inference lock fixed 160 normalized public pairs. Order was balanced, units and lengths only approximately. Two CyVerse A16s ran Q4_K_M with Qwen thinking off. The same-source llama.cpp rebuild differed from the historical binary. Laptop fit remains untested. Phi-4 replaced the unavailable main verifier with adapted checks and 60 balanced controls. All 20 development pairs stayed unscored. Three restarts preserved all saved replies. Two libraries changed hashes at the first restart. Later runs reused that build.
