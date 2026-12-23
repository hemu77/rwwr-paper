# Right Words, Wrong Record

When a document changes or a command is retried, a plausible answer can describe the wrong version. This repository accompanies a study of what a host program can verify before and after a small language model answers.

**For the professor:** if you are completing the blind annotation, use the five-part workbook that you received privately, beginning with its Start here sheet. Return it before reading the research discussion. Then start with the [30-minute briefing](BRIEFING_FOR_PROFESSOR.md) and [paper reading edition](paper/reading-edition.pdf). Both date from 6 December and do not cover the later follow-ups below.

**For an auditor:** run `python -B reproduce.py` from this directory. No account, GPU, packages or network required. It compares counts computed from privately graded, unlinked responses with the frozen reporting cells and checks the plotted numbers. It does not regrade the documents or run any model. The follow-ups have their own offline checks: `python -B experiments/name-free-questions/check.py` and `python -B experiments/real-documents/check.py`.

| Question | Where to look |
|---|---|
| What happened when two questions required different answers on the same records? | [Paired-question follow-up, aggregate results and LaTeX](experiments/paired-questions/) |
| What if the question does not name the field? Should a host hide the old record, or show it and check the answer? | [Name-free questions and answer checks: two follow-ups and two added policy comparisons, with plans, code and statistics](experiments/name-free-questions/) |
| Do the results hold on real documents that their publishers changed? | [Real documents: 81 publishers, 11 kinds of source, seven readers, with plans, code and statistics](experiments/real-documents/) |
| Which experiment supports each paper result? | [Paper-to-experiment map, paired weight-edit evidence, controls and missing runs](experiments/README.md) |
| What worked, and what failed before the paper? | [Clickable historical run register](experiments/HISTORICAL_RUNS.md), [experiment log](EXPERIMENT_LOG.md) |
| Which models, data and hardware? | [Models](MODELS.md), [data](DATA.md), [environment extract](results/frozen/env.public.json) |
| How do I rerun the checks or draw the figures? | [Reproduction](REPRODUCE.md), [figure number ledger](paper/figures/NUMBER_SOURCES.md) |
| Where is the actual experiment code? | [Source directory and coverage index](code/README.md), [historical scripts](code/archive/) |
| What has been withheld? | [Artifact ledger](ARTIFACTS.md), [annotation release conditions](annotation/README.md) |

This is the **pre-annotation release**, not a full public replay. The original statistics, manuscript and private audit packets are unchanged. The public statistics omit answer-revealing fields; the public paper is a marked reading edition. There are no product sources, weights, desktop recordings or private logs. Once the worksheet is returned, eligible files can be added in a later commit after a rights and privacy check.

Submission handling (planned): “Not linked from the anonymous submission; preprint policy per ACL ARR.” No paper was submitted by publishing these artifacts. This is not an acceptance notice or a ruling on venue policy.
