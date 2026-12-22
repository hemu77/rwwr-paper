# From changing weights to checking records

These are distinct populations. Do not pool them or treat repeated prompts as independent observations. [Pilot evidence](pilots/README.md) · [December results](results/frozen/stats.public.json).

| Date (2026) | Test | Observation and decision |
|---|---|---|
| Nov 4 | First LoRA adapter | Stock and adapter both 63/64. The test offered little room for improvement. |
| Nov 5 | New adapter, matched Q4 exports | 89→98/144; paired p rounded to 0.122. Freshness fell 21→14/24. Not promoted. |
| Nov 5 | Direct tensor edit, separate from LoRA | 61→60/72 overall; new binding cases tied at 29/32. No gain from the selected edit. |
| Nov 6 | Remove blocks; mute individual heads | A smaller block-31 cut tied a short test but chose an obsolete long-document value. For one block-24 head, muting changed a matched wording result from 8/8 to 2/8; not a general-purpose “evidence head.” |
| Nov 6 | Structured reply | Malformed replies fell from 20 to zero, but unsupported numeric answers on the 16 missing-or-conflicting-evidence cases rose from 2 to 16. Overall remained 8/32. Valid syntax is not verification. |
| Nov 7–8 | Command receipts, conflicts and readback | On 30 fixed Windows receipt cases the host improved 24→30/30 after preserving conflicts; stock stayed 16/30. Same-case replay, not a new holdout. Windows guest checks and Dell readbacks are separate from the Linux exit study and do not establish end-to-end voice reliability. |
| Nov 9 | Reader pilot | On one fresh diagnostic direct answering scored 23/48 versus 38/48 with examples; other populations remained separate. |
| Nov 13 | Neuron analysis and activation patches | Ranked interventions did not beat controls on the donor-following check (0/12). No production weight change. |
| Nov 22 protocol | Repeated synthetic views | Coupled method passed all views on 13/30 bases vs 1/30 for the filter. Deterministic repetitions were not new examples. |
| Dec 3 | Relation-swap diagnostic | Stock and the relation-check prompt each passed zero of 12 entire families. Grammatical structure alone did not settle conflicting evidence. |
| Dec 4–5 | Verification, freeze and study | First labeling trial retained 1/25. Later blind verification compared 164 and 650 checks with construction references. Neither is human ground truth. The failed shortcut gate stayed in the record; models, benchmarks and command exits were reported separately. |
| Dec 5 | Deployment follow-up | Qwen3.5 BF16 failed to serve. Q4 produced a complete post-closure block; no claims about the causal effect of quantization. |
| Dec 5–6 | Paper reviews and figure revision | Replaced a confounded reader/format comparison with matched Q4, removed a superiority claim and reported measured Q4 exits. The later figure edition revised the presentation. The original manuscript is not overwritten by this package. |
| Dec 21 | Paired questions | 160 fresh pairs with two questions per record. Hiding the archive raised Qwen3-4B strict passes from 0 to 42. A lookup on the quoted field name still solved every item, so the test needed a harder version. [Results](experiments/paired-questions/README.md). |
| Dec 22 | Name-free questions and answer checks | 268 pairs without the field name, then 140 fresh pairs in a separate plan. Showing both records and rejecting answers the current record does not print beat hiding the archive for three of four readers (Qwen3-4B 116 vs 81), but lost when neither record had the field (36 vs 81 over five views). Asking the reader to check its own field helped three readers and hurt one. [Results](experiments/name-free-questions/README.md). |
| Dec 22 | Added host policies on the same 140 pairs (exploratory) | Repeating the comparison with a JSON grammar on every reply kept the gain for the three Qwen3 readers over four views (Qwen3-4B 116 vs 73), so output format does not explain it. A reader that only chooses a field name, with the host looking up the value, came within six pairs of the best policy over five views for every reader, but no fresh items have tested it. [Results](experiments/name-free-questions/README.md#added-comparisons-on-the-same-140-pairs-exploratory). |
