# Experiment source inventory

[SOURCE_COVERAGE.json](SOURCE_COVERAGE.json) is the file-level index. Search by original filename, study folder, status or digest. Identical snapshots share one public copy. “Included-source-only” means notebook code cells without outputs/metadata, or a research-root path made relative. General application tooling is out of scope.

The [archive](archive/) preserves historical research code, including pilot alternatives and partial experiments. It is **not** a set of commands to execute on a personal desktop. Archival scripts can start compute, write model copies, require private inputs, or depend on their historical directory layouts. Use the tested [CPU replay](../REPRODUCE.md) instead.

The public edition omits private product integrations, credential/custody operations, embedded notebook payloads, and files that disclose or allow reconstruction of annotation answers. Their register entries give a reason instead of a misleading runnable stub. Reassess held files after consent, annotation and source clearance. The published ZIP is made from the repository commit; it does not carry a second hidden payload.

The headline [question-blind numeric rules](scoring/numeric_rules.py) are extracted from the original freeze builder without its restricted row joins. They reproduced all four frozen counts privately: always UNKNOWN 0, first numeric in current 128, first numeric in the first line 70, and current-minus-archived 132, each out of 133 lineages. The public suite exercises the same selection logic on independent toy strings. The [exit verifier](host_verifier/README.md) is documented as policy, not represented as the original product integration.
