# Plan: two more model families on the real documents
Private hash-committed plan, written before any request to these readers. Date: 2026-12-23 (UTC).

The four readers of plan 5 come from two model families, and their results on the real documents are known. Three further readers from two other families now get exactly the same requests: Gemma 3 4B IT, Gemma 3 12B IT and Granite 4.1 8B, each at Q4_K_M from the files below. Documents, questions, prompts, grammar, server, code and scoring are those of plan 5 (freeze 8bb57dc00295fd91704f9522e410fea7be29f2092f81dbc1bb9dc5291d65cece), without any change. No reader is dropped because of its results.

Planned contrasts for each reader, both records with answer check minus current record with answer check, publisher-level sign-flip test, Holm over three within a reader:
1. Correct abstention on removed facts. Expected direction, from the earlier readers: gain.
2. Correct abstention on never-stated facts. Expected: loss or no difference.
3. Correct answers on stated facts. Expected: small loss or no difference.
Also expected, exploratory: the value check raises the total for readers that rarely reject right answers and lowers it for the others.
All results are reported whatever their direction. If the server cannot load a file, the reader is reported as not run.

882e8d2db44dc554fb0ea5077cb7e4bc49e7342a1f0da57901c0802ea21a0863 ggml-org/gemma-3-4b-it-GGUF d0976223747697cb51e056d85c532013931fe52e gemma-3-4b-it-Q4_K_M.gguf
7bb69bff3f48a7b642355d64a90e481182a7794707b3133890646b1efa778ff5 ggml-org/gemma-3-12b-it-GGUF ec0cbabd8dbff316f659876a50202295c3c4a314 gemma-3-12b-it-Q4_K_M.gguf
ed902ac9eb6adce5a90c6a08c8ea201b50e23fdc5976d1cd0362006afac5309e ibm-granite/granite-4.1-8b-GGUF 865b82c2e7970d82e3731278c88c57ae7138359c granite-4.1-8b-Q4_K_M.gguf
