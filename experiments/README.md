# Which experiments support this paper?

The December paper asks a narrower question than the earlier model-development work: **can a small reader tell which record applies, and which parts can the host check directly?** Use the first table to audit the paper. Use the second section to inspect the earlier interventions that motivated it. They are different studies on different populations; adding their sample sizes or comparing their percentages across dates does not measure progress.

## December: trace a result from the paper

All paths in the **result** column refer to keys in the [frozen public statistics](../results/frozen/stats.public.json), unless linked otherwise. The [unlinked counts](../results/runs/unlinked-outcome-counts.json) support the public CPU replay. The [figure ledger](../paper/figures/NUMBER_SOURCES.md) identifies the cells used in the figures.

| Paper experiment or check | Method | Result and scope |
|---|---|---|
| Label calibration, blind verification, freeze and shortcut check | [Agreement code](../code/labels/agreement.py), [blind-data boundary](../annotation/README.md) | `earlier.calibration`, `freeze`, `host_rules`; [verifier job records](../results/frozen/verifier-jobs.json). Construction and agent verification, not human ground truth. No example-level judgements released. |
| Structured revision sensitivity: original acquisition | [Request arms](../code/harness/requests_grid.py), [exact scoring](../code/scoring/score_exact.py), [statistical analysis](../code/stats/stats.py) | `natural`, `groups`, `primary_paired`, `gain_components`, `host_rules`, `source_field_sensitivity`. Distinguish answerable revisions from constructed deletions. The question-blind rule is a comparator, not a language model. |
| Publisher/template sensitivity and paired comparisons | [Population reporting](../code/archive/qb-night-2026-12-04/continuation06/population_tables.py) | `paired_sensitivity`, `freeze.by_source`, `groups`. Lineages, not individual views, are the primary resampling units. |
| External transfer: ConflictBank and FaithEval | [Sampling](../code/data_build/external_data.py), [exact scoring](../code/scoring/score_exact.py) | `external` is the strict result. `exploratory_conflictbank` uses a different parser; it does not replace the registered score. These are two separate populations. |
| Linux recorded process exits: original and retry cases | [Exit inputs](../code/archive/qb-night-2026-12-04/serving03/exit_inputs.py), [replay harness](../code/archive/source-manifest-2026-11-07/verify_wired_exit_replay.py) | `exit`, `host_exit`; distinguish 16 original cases and 32 retry cases from 48 independent command launches. Checking a recorded exit is not testing GUI completion. |
| Matched Q4 serving comparison | [Replay preparation](../code/archive/qb-night-2026-12-04/continuation07/prepare_replay.py) | `q4_vs_bf16`, `execution_coverage`. Changing format also changed the backend. Compare within reader; unserved arms have no accuracy score. |
| Post-closure Qwen3.5 follow-up | [Staged replay](../code/archive/qb-night-2026-12-04/continuation08/replay_staged.py), [scorer](../code/archive/qb-night-2026-12-04/continuation08/score08.py) | `post_close_followup.formats` contains revision, external and exit cells. BF16 yielded no predictions. Q4 returned; 133/133 was the best of eight post-closure revision arms, not evidence of superiority over the 132/133 rule. |
| Paired questions on revision records (21 December) | [Results and limits](paired-questions/README.md) | [Statistics](paired-questions/stats.json). 160 new pairs, three readers. A separate population from the lineages above. |
| Name-free questions and answer checks (22 December) | [Plan 1](name-free-questions/plan-name-free.md), [plan 2](name-free-questions/plan-confirmation.md), [request builder](name-free-questions/code/core.py), [results and limits](name-free-questions/README.md) | [Statistics](name-free-questions/stats.json). 268 pairs, then 140 fresh pairs, four readers. Run `python -B experiments/name-free-questions/check.py` to recheck the arithmetic. |
| Real documents with real revisions (23 December) | [Plan](real-documents/plan-real-documents.md), [further readers](real-documents/plan-further-readers.md), [stronger prompts](real-documents/plan-stronger-prompts.md), [value check](real-documents/plan-value-check.md), [request builder](real-documents/code/core5.py), [results and limits](real-documents/README.md) | [Statistics](real-documents/stats.json). 81 documents, 291 questions, seven readers. Run `python -B experiments/real-documents/check.py` to recheck the arithmetic. |
| Serving failures, time cuts and compute | [Model inventory](../MODELS.md), [environment extract](../results/frozen/env.public.json) | `execution_coverage`, `analysis_compute`, `post_close_followup.formats.*.status`. A zero **reply count** is not a zero **score**. The later replay shared an allocation. |

## November: what actually happened to the weights?

| Intervention | Compare | Stock → candidate | What changed |
|---|---|---:|---|
| First trained adapter | Same 64 fixtures | 63 → 63 | No paired gains or losses. Stock was also rerun after the candidate. |
| Second trained adapter, NF4 | Same 144 world/family pairs | 84 → 108 | 27 gains, 3 losses. This result does not establish a deployment improvement. |
| Same second comparison, matched Q4 exports | Same 144 pairs | 89 → 98 | 18 gains, 9 losses; all nine losses were freshness decisions. The *net* freshness change was −7 because two freshness decisions improved. |
| Direct block-24 tensor edit, not training | 72 fixtures | 61 → 60 | One loss, no gains. Sham, opposite direction, random direction, alternate position and restoration each matched stock correctness on every case in this run. |
| Inference-time activation patch | 12 directions from six transfer pairs per intervention | Ranked, random and sham: 0 donor matches and 10 target matches each | This changes activations during inference, not the stored model. It did not establish a causal edit for deployment. |

[Machine-readable paired outcomes, controls, and source-file fingerprints](historical-results.json) · [recount code](recount.py) · [original training code](../code/archive/qwen-layer-v2-2026-11-05/run_v2.py) · [matched export evaluator](../code/archive/qwen-layer-v2-2026-11-05/evaluate_gguf_aligned.py) · [direct tensor-edit code](../code/archive/direct-weight-2026-11-05/cloud-recovered/direct-weight-sources-20261105/weights.py).

The scoring script re-parses the second adapter's stored replies and requires agreement with its recorded scores. It pairs by world and task family, rejects duplicate/missing partners and then discards case identity. For the direct edit and first adapter it recounts recorded correctness; it does not claim an independent semantic regrade. Reported exact paired probabilities use discordant **cases**, without adjustment for multiple endpoints or clustering of six cases per world. They are descriptive. No weights are distributed.

## Follow the other experiments

Open the [clickable historical run register](HISTORICAL_RUNS.md) for each result and its public method. The [machine-readable register](study-register.json) adds whole-source-file fingerprints. These cover field/forecast probes, binding and transfer, adapter/export and edit controls, block removal, attention heads, long documents, forced JSON, RFC rule verification, pointer-inspired networks, retrieval and receipt studies, Windows gateway and blocked audio checks, fixed and few-shot readers, activation patches, the repeated synthetic pilot and the relation-swap diagnostic. A replay or retrospective analysis is identified as such; it is not a second independent run.

The [historical outcome tables](historical-results.json) additionally break out:

- `reader_pilots.documents`: correct cited answers or correct abstentions in the 72-view conflict/distraction experiment, not the December score.
- `reader_pilots.retrieval`: evidence offered (`hit`), strict decision correct, whether an answer was given, and whole four-view bundles passed. Having the evidence available is not answering from it.
- `reader_pilots.natural`: semantic decision/value on the **32-view** ordinary-prose follow-up; not the separate **48-case** reader diagnostic or its stricter citation score.
- `reader_pilots.windows`: verdict **and** exit code, before/after on the same cases. A = stock, B = host, C = host plus wording; `unchanged` was checked on every input row.
- `reader_pilots.synthetic_pilot_reported`: archived CPU pilot scores for all three methods, checked against the recorded dispatch count and whole-log digest. The program that ran those requests is not bundled as a standalone historical runner. These are saved scores, not a public regrade of the private fixtures.

## What can a third party verify?

From the repository root run `python -B reproduce.py` and `python -B experiments/verify.py`, and for the later tests `python -B experiments/name-free-questions/check.py` and `python -B experiments/real-documents/check.py`. These require no packages, GPU or credentials. The first checks the December report against unlinked counts; the second checks the historical pair arithmetic and reconciles the December block inventory. A custodian with the authorized source tree can additionally run `python -B experiments/build.py <research-root>` to rederive and byte-compare both historical files. Running that command without the originals is **not** a public raw-data reproduction.

No raw prompts, per-item judgments, private desktop records, model binaries or private product code are included. Some historical studies have a report checksum and code but no public raw observations. A checksum identifies the retained file; it does not prove its contents to someone who cannot inspect it. See the [withheld-artifact rules](../ARTIFACTS.md), [code coverage ledger](../code/SOURCE_COVERAGE.json) and [separate anonymous-submission policy](../README.md). The inventory describes saved records, not an independent inventory of the cloud account.
