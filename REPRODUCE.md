# Reproduce the public numbers

1. Extract the ZIP or clone the repository. Use Python 3.11. From the directory containing this file: `python -B reproduce.py`. The program terminates with an error on a mismatch. No installation or inference is needed.
2. Compare any plotted quantity to [the figure ledger](paper/figures/NUMBER_SOURCES.md). JSON pointers refer to the canonical statistics; the same result cells are in [the public view](results/frozen/stats.public.json). The exact original digest is recorded in [the artifact ledger](results/frozen/withheld-artifacts.json).
3. To redraw the four quantitative figures, create a virtual environment, install `requirements.txt`, and set `RWWR_FIGURE_OUT` to a **new empty output directory outside the checkout**. Run `python code/figures/render_public.py`. Compare the generated `fig_data.json` **records** with the originals; input filename and provenance hash differ by design. Matplotlib/font versions can change PDF bytes without changing the numbers. The two remaining diagrams contain no measurements.
4. For the reading-edition TeX, see [style and build instructions](paper/source/STYLE.md). It is not the submission file.

5. Check the December follow-ups: `python -B experiments/name-free-questions/check.py` and `python -B experiments/real-documents/check.py`. They check the arithmetic of the published aggregates. They cannot rerun the publisher-level tests, because per-question outcomes are withheld until the annotation is returned.

The document replay counts four correctness bits for each lineage and arm, then publishes only the frequency of each bit pattern. There is no cross-arm item identifier. External and exit results have counts by stratum; partial runs retain their actual coverage. These counts came from the saved completions, not from drawing samples with the paper's percentages. The public check does not reproduce private annotation, verify raw text itself, or refit publisher-cluster intervals from the source rows.

Inference is a separate operation. The main study of 4–5 December used one CyVerse NVIDIA A16 at a time (the follow-ups used up to two): BF16 vLLM and Q4_K_M llama.cpp, temperature zero. The total allocation was 31,376 seconds including setup, idle time and failed service launches. See [models](MODELS.md), [the public environment extract](results/frozen/env.public.json) and [the request/transport implementations](code/harness/). Restricted source data and matching key are needed to rerun the actual study; this package never starts a GPU.

To enable the staged-file secret check in a development clone, install Gitleaks and run `git config core.hooksPath .githooks`.

For the original figure label spacing, install Liberation Sans and Liberation Mono. Without them the numeric replay is unchanged, but fallback fonts can cause overlapping text. Use the supplied vector PDFs for the original layout.
