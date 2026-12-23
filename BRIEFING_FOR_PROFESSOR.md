# Right Words, Wrong Record: a 30-minute briefing

**If you are annotating, finish and return the separate worksheet first.** The discussion below explains the study design and results. It is not an annotation guide.

## What did we learn? · 3 minutes

A desktop assistant can quote the right words from the wrong record. We tested whether changing the reader’s instructions or resolving record identity in ordinary software was more reliable. On 133 paired document revisions, a rule that never saw the question passed all four tests on 132 lineages. Qwen3-4B passed 126 with its full BF16 prompt and zero with the record filter alone. On 48 questions about recorded command outcomes, the host answered 48 correctly; the two BF16 readers with complete results answered 31 and 30. The first result exposes a shortcut in the benchmark. The second shows when giving the model a verification job is unnecessary. Neither establishes general desktop competence. [Study tables](results/frozen/stats.public.json) · [Paper](paper/reading-edition.pdf)

The motivation was a private offline assistant on a laptop with a 4 GB GPU. Imagine an old notice containing a Wi-Fi password and a new notice retiring it. A model that faithfully quotes the old password has not hallucinated its characters. It has made a more consequential mistake: treating a historical fact as permission to use it now. This example is illustrative; it contains no actual credential. The December reader comparison ran on an A16, not the laptop. [Environment](results/frozen/env.public.json) · [History](EXPERIMENT_LOG.md)

## What we changed, and why · 6 minutes

We first worked on the reader itself. The November adapter improved its total on a mixed test after quantization, but made the freshness subset worse. A direct weight edit, block removal, attention-head muting and neuron interventions did not produce a robust replacement. Forcing a reply to be valid JSON removed formatting errors but could make a model commit more often to an unsupported value. Field and receipt experiments suggested a cheaper alternative: when the host already knows which revision or invocation a question names, preserve that identity and check it before generating prose. The [dated experiment log](EXPERIMENT_LOG.md) separates these pilots, including negative results, from the December study.

The first labelers tried to answer from competing versions; only 1 of 25 pilot lineages cleared the protocol. In the later protocol, a separate model checked whether the question and its proposed support agreed with the eligible text. Claude Fable 5.2 is the operator-reported verifier; the exact deployment snapshot was not logged. Eight fresh contexts divided the main packet: **one judgment per item**, not eight independent votes. No human provided the labels used in these results. We are withholding the verifier’s answer breakdown while your annotation is open. [Reading edition](paper/reading-edition.pdf) · [Release conditions](annotation/README.md)

## How the experiment works · 5 minutes

```mermaid
flowchart TD
    A["A question and dated revisions"] --> B["Four views: original, edit current, edit archived, remove support"]
    B --> C["Host rule: compare numeric candidates without reading the question"]
    B --> D["Reader: filter on/off × quote-or-abstain on/off × grammar on/off"]
    C --> E["Pass a lineage only if all four answers are exact"]
    D --> E
    F["Separate task: question names a command attempt"] --> G["Recorded observations with attempt ID and exit status"]
    G --> H["Host checks the matching record"]
    G --> I["Reader returns YES, NO or UNKNOWN"]
    H --> J["Compare with fixture verdict; never rerun the command"]
    I --> J
```

A **lineage** is a question tied to successive versions of a source; a **view** changes what the reader sees. An **arm** is one of eight combinations. The **filter** hides ineligible records. **Quote-or-abstain** asks for the shortest exact span or UNKNOWN. **Grammar** constrains the reply’s JSON shape; it cannot make the contents true. **BF16** and **Q4** are numeric representations, here served by different software: these are serving-stack comparisons, not the isolated effect of quantization. [Request construction](code/harness/requests_grid.py) · [Exact scorer](code/scoring/score_exact.py)

## Read the results · 9 minutes

| Structured revisions: all four correct | Lineages | 95% lineage-bootstrap interval |
|---|---:|---:|
| Question-blind current-minus-archived rule | 132/133 | 97.7–100% |
| Qwen3-4B BF16/off, filter alone | 0/133 | 0–0% |
| Qwen3-4B BF16/off, full method | 126/133 | 91.0–98.5% |
| Ministral 3 3B BF16/off, full method | 1/133 | 0–2.3% |
| Qwen3-4B Q4/off, full method | 129/133 | 94.0–99.2% |
| Qwen3.5-4B Q4/off, full method, post-closure | 133/133 | 100–100% |

[Source: host_rules, natural and post_close_followup](results/frozen/stats.public.json). The best original count, 129, was shared by three Qwen3 arms, including BF16 with thinking on. Percentile intervals collapse at an endpoint; 100–100% is **not** a guarantee for another sample. The follow-up’s best of eight arms passed one more lineage than the rule, not evidence of general superiority. Qwen3.5 BF16 timed out and returned no predictions. Its score is missing, not zero.

What improved? On Qwen3 BF16, adding the full method moved supported answers from 379 to 395 of 399, but correct abstentions on constructed removals from 0 to 128 of 133. With the filter and instruction, removing the grammar still gave 126/133. The instruction, not the grammar, explains the observed primary contrast here. The publishers are not interchangeable: re-sampling whole publishers gives a much wider interval for the gain than re-sampling individual lineages. [Gain decomposition and sensitivity](results/frozen/stats.public.json)

| Recorded exits | Original cases | Retry/missing cases | Combined |
|---|---:|---:|---:|
| Host verifier | 16/16 | 32/32 | 48/48 |
| Qwen3-4B BF16/off | 12/16 | 19/32 | 31/48 |
| Ministral BF16/off | 13/16 | 17/32 | 30/48 |
| Ministral Q4/off | 16/16 | 29/32 | 45/48 |
| Qwen3.5-4B Q4/off, follow-up | 14/16 | 21/32 | 35/48 |

[Source: exit, host_exit and post_close_followup](results/frozen/stats.public.json). The 48 case views are not 48 independent processes. Four Linux programs supplied **24 distinct invocation IDs**. Sixteen views covered success, failure, the wrong invocation and redaction; 32 tested retries in both directions and different evidence conditions. The reader saw a question naming an invocation, one or two JSON observations and the decision rule. It did not see a terminal or act in a GUI. Fixture construction and real return codes established 12 YES, 12 NO and 24 UNKNOWN verdicts; no model set these labels. [Verifier policy](code/host_verifier/README.md)

As a separate check, on the strict grounded-plus-grammar BF16/off arm Qwen3 passed 292/300 ConflictBank items and 101/300 FaithEval items; Ministral passed 155/300 and 39/300. Output format and exact matching matter. A reparsed ConflictBank result is exploratory, not a substitute for strict scoring. [External tables and intervals](results/frozen/stats.public.json) · [Sample IDs](results/frozen/external-ids.json)

## What would change my mind? · 4 minutes

NOAA and BLS supply 127/133 lineages. Many questions can therefore be answered by identifying the changed numeric field. Removals were constructed; labels were agent-verified with no human annotation yet. We tested small readers, one Q4 format and recorded exits—not whether a program achieved a real-world effect. The **earliest verified saved result** of the prespecified 2% shortcut check is the freeze summary at **19:35:36 UTC on December 4, 2026** (file time, not a certified timestamp). This was before these reader requests but after the external study started. At 132/133 the shortcut failed the gate. A stronger next experiment needs unrelated publishers, independent human labels and cases on which identifying the only changed number is insufficient. [Freeze and publisher counts](results/frozen/stats.public.json) · [Number provenance](paper/figures/NUMBER_SOURCES.md)

## What I would like from you · 3 minutes

- Complete the private 200-item yes/no sheet first (budget about 2–2½ hours); flag unclear items and return it privately. A second private packet, the annotation workbook of 23 December, covers the later tests; please return it too before reading their results.
- Would ACL main, Findings or a workshop best fit this evidence? Is the human sample enough to assess the agent-verified labels? What would you require before submission?
- Discuss contributions and author order before any submission. January 4, 2027 is the project’s target, not a claim of acceptance or a substitute for the [official ARR dates](https://aclrollingreview.org/dates).

[Reproduce the numbers without a GPU](REPRODUCE.md). [Models and weights](MODELS.md), [sources and rights](DATA.md), and [withheld artifacts](ARTIFACTS.md) explain the boundaries. The Overleaf project and CyVerse custody records are private. No public link is planned for the anonymous submission.
