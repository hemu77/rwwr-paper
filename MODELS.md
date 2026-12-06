# Models

[Verifier identities and exact quantized weight digests](results/frozen/verifier-jobs.json). Recorded names: GLM-4 9B at Q4_0; Phi-4 14B at Q4_K_M. The calibration registry did not preserve all individual download sizes. Do not substitute runtime memory usage for file size.

Research weights are not distributed. Each reader link fixes the repository revision, not a changing branch. File sizes and digests for individual shards, including ancillary files, are in [the asset index](results/frozen/model-assets.json). “Indexed” is not proof that a backend returned a prediction.

| Reader | Format | Recorded artifact size (bytes) | Revision |
|---|---|---:|---|
| Qwen/Qwen3-4B | bf16 | 8,060,925,056 | [1cfa9a7208912126459214e8b04321603b3df60c](https://huggingface.co/Qwen/Qwen3-4B/tree/1cfa9a7208912126459214e8b04321603b3df60c) |
| ggml-org/Qwen3-4B-GGUF | q4 | 2,497,280,761 | [2f3b082b1356a6123f7ed71e65aea340da25d53c](https://huggingface.co/ggml-org/Qwen3-4B-GGUF/tree/2f3b082b1356a6123f7ed71e65aea340da25d53c) |
| Qwen/Qwen3.5-4B | bf16 | 9,342,905,514 | [851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a](https://huggingface.co/Qwen/Qwen3.5-4B/tree/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a) |
| ggml-org/Qwen3.5-4B-GGUF | q4 | 3,032,092,016 | [8d43d974efc48399cb58957ad49c8b26bf5a109c](https://huggingface.co/ggml-org/Qwen3.5-4B-GGUF/tree/8d43d974efc48399cb58957ad49c8b26bf5a109c) |
| mistralai/Ministral-3-3B-Instruct-2512-BF16 | bf16 | 7,732,491,354 | [ef287ce8b4b5f858eaf679e9d6402265beb8624f](https://huggingface.co/mistralai/Ministral-3-3B-Instruct-2512-BF16/tree/ef287ce8b4b5f858eaf679e9d6402265beb8624f) |
| mistralai/Ministral-3-3B-Instruct-2512-GGUF | q4 | 2,147,026,174 | [eb599d408350ea2bb60452cb86be7c7b2fc28227](https://huggingface.co/mistralai/Ministral-3-3B-Instruct-2512-GGUF/tree/eb599d408350ea2bb60452cb86be7c7b2fc28227) |

BF16 was served with vLLM; Q4_K_M with llama.cpp. These comparisons change backend as well as representation. Qwen3.5 BF16 timed out: no score. Ministral was text-only without a runtime thinking toggle.

Development annotation used Mistral-7B-Instruct-v0.3 and Phi-3.5-mini: exact quantized asset hashes and repository revisions are in [the environment extract](results/frozen/env.public.json). Later GLM-4 and Phi-4 verifier trials were not the final label source. Claude Fable 5.2 is the operator-reported final verifier; exact deployment snapshot, weights and file digest are unavailable. It did not judge the reader answers.
