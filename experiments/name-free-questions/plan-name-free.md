# Preregistration: name-free questions, unlabelled records and a field check
Private hash-committed plan, written before any request was sent to a model on these inputs. Date: 2026-12-22 (UTC).

## Why
In the previous paired-question test every question quoted the field name, so a lookup on that name solved all items. It also did not test the recommended field check, or records without a status label, or a reader above 8B. This plan was written with full knowledge of those earlier results; it is a follow-up, not an independent replication.

## Items (268 pairs)
- Set A: 159 of the 160 earlier pairs, with byte-identical records and a new question that does not use the field name. One pair is excluded because a package has no official description to paraphrase. Readers have been run on these records before, with other questions.
- Set B: 109 new pairs from seven new kinds of source: country demographic and economic profiles, infectious-disease reports, Electron and Kubernetes component versions, Rust crate contents, npm package contents.
- Each pair has two current-record fields, two questions and the four views of the earlier test. Questions were written by an AI assistant from the field meaning or the official package description. No person has checked them. Phi-4 14B judges blind whether each question matches each field name; agreement is reported and no item is changed or dropped because of it.
- Lexical gate: a question may not share a telltale word (equal word, common four-letter prefix or containment) with one field and not the other. A word-overlap rule must solve at most 2% of original views. It solves 0/268; a character-trigram rule solves 30/268 (named wording: 268/268).

## Conditions (each view and question)
named-110, free-110, free-010, free-111 (JSON grammar), and free-010-nolabel (both records shown with dates but no status field). All use the quote-or-abstain instruction. Identical requests are sent once.
Field check: a separate request asks the same reader whether a field name states what the question asks for (YES/NO grammar, no values shown). The host keeps an answer only if it is printed in the current record under exactly one field and the reader said YES for that field; otherwise the answer becomes UNKNOWN.

## Readers
Qwen3-4B (primary), Ministral 3 3B Instruct, Qwen3-8B, Qwen3-14B (new, larger). All Q4_K_M, llama.cpp source revision 16daf82, thinking off, temperature 0, seed 412, at most 160 new tokens.

## Scoring
Primary scoring is the lenient reading fixed here in advance: a whole-reply Markdown code fence is unwrapped and a bare UNKNOWN is an abstention; otherwise the reply must be a JSON object with one string field that equals the reference exactly. Strict scoring is reported beside it. A pair passes when all eight answers over four views are correct.

## Primary family (Qwen3-4B, four two-sided exact sign tests on pairs, Holm-corrected)
1. free-110 vs free-010, all views: does hiding the archive still help?
2. free-110 with field check vs without, all views: does the check help?
3. free-010 vs free-010-nolabel, both original-view answers exact: does the status label help? (All-views passes are expected at the floor here.)
4. free-110 vs named-110, all views: does removing the field name hurt?
95% intervals resample whole template families (15), 10,000 draws; publisher resampling is a sensitivity analysis.

## Secondary and descriptive
The same four contrasts for the other readers; sets A and B separately; strict scoring; results by family; the kinds of wrong answer when the requested field is missing; accuracy of the YES/NO check; check applied to free-010 and free-111. No ranking of readers is claimed.

## Rules
All results are reported whatever their direction. No item, wording, scorer or prompt changes after the hash. Infrastructure failures are resumed by request identifier; a returned reply is never retried. Four development pairs are used only to test the pipeline and are never scored.
