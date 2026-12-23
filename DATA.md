# Data, custody and redistribution

| Population | What is included | What is not included |
|---|---|---|
| 133 structured revision lineages | [Aggregate counts by publisher/field](results/frozen/stats.public.json), unlinked outcome counts | Source passages, keyed revision pairs, individual scores. These can reconstruct blind answers. |
| ConflictBank, FaithEval | [600 sampled IDs](results/frozen/external-ids.json), [pinned upstream files and digests](results/frozen/external-revisions.json), [historical sampling implementation](code/data_build/external_data.py) | No source texts, questions, options, answer key or model replies. Upstream terms apply. |
| Recorded exits | Host policy, fixture design and aggregate results | No desktop logs, local process arguments, home paths, account names, or other personal machine records. |
| Verification, annotation, pilot material | Methods and summary evidence | No votes or joining keys. Blank worksheets still contain source text; the owner distributes the sheet privately, not as part of the public code licence. |
| Name-free questions (268 + 140 pairs) | [Plans, code and aggregate statistics](experiments/name-free-questions/) | Items, question wording, replies. |
| Real documents (81 passages, 291 questions) | [Plans, code, aggregate statistics and section counts](experiments/real-documents/) | Passages, questions, answers, replies, per-question outcomes. |

Primary publisher families: [NOAA/NHC advisory archive](https://www.nhc.noaa.gov/archive/), [BLS Occupational Outlook Handbook](https://www.bls.gov/ooh/), [UK legislation](https://www.legislation.gov.uk/), [GOV.UK Smart Answers](https://github.com/alphagov/smart-answers), [Python developer guide](https://github.com/python/devguide), and [eCFR](https://www.ecfr.gov/). Government hosting alone is not a blanket licence for all embedded material. No permission to redistribute source passages was assumed. Exact per-lineage source-to-question links remain embargoed because they can act as an answer lookup.

The external sampler's original code reads remote upstream assets and writes local material. Do not run it in the tracked repository or upload what it downloads. It is historical source, not an offline quick-start. Check upstream revisions against the frozen index; the original FaithEval branch lookup was mutable. We do not claim that a current branch reproduces the frozen sample.
