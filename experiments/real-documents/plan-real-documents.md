# Plan: real documents with real revisions
Private hash-committed plan, written before any model request on these documents. Date: 2026-12-23 (UTC).

## Why
The earlier tests use short records with two fields, seven families in the confirmation test, one dominant publisher, archived values that never equal current ones and deletions that we made. This test uses prose, one document for each publisher, and changes that the publishers made themselves.

## Documents
We cloned 168 public repositories chosen by name in eleven kinds of source before any passage was read. For each file with at least three commits we took the latest version and the version at least two years older (or one year, if the file is younger). A program extracted sections that exist under the same heading in both versions, have 90 to 480 words in each, are mostly prose and lost at least one number. It ranked them by the number of changed numbers and kept the best section for each publisher (87). Six were dropped on reading: no usable fact, not English, or a code or table layout. 81 documents from 81 publishers remain. Passages are the extracted text without markup.

## Questions
An AI assistant wrote 291 questions while reading both versions. Kinds, checked by program against the text: changed (both versions state the fact with different values), kept (same value), new (only the current version states it), removed (only the archived version states it), never (neither states it). Reference: the current value, or UNKNOWN for removed and never.

## Readers and requests
Qwen3-4B (primary), Ministral 3 3B Instruct, Qwen3-8B, Qwen3-14B; files, quantization and server source as before; temperature 0; every reply under a JSON grammar. Arms: both records, or current record only, with the instruction and layout of the earlier tests. Then two further designs: the reader is asked whether the current passage states that its own answer is the answer (value check), and the reader picks a numbered line of the current passage or NONE and then answers from that line alone (choose a line).

## Scoring
A reply is right if it contains the reference value, adds at most six words and adds no other number; case, punctuation and units attached to numbers are ignored. For removed and never, only UNKNOWN is right. Answer check: a reply that the current passage does not print as a token sequence becomes UNKNOWN. Malformed replies are wrong.

## Planned contrasts, for each reader: both records with answer check minus current record with answer check
1. Correct abstention on removed facts.
2. Correct abstention on never-stated facts.
3. Correct answers on stated facts (changed, kept, new).
The unit is the publisher. Two-sided sign-flip test over the publishers' net gains (exact by dynamic programming), Holm over three within a reader. 95% intervals resample publishers, 10,000 draws. No direction is predicted.

## Also reported
All questions together; each kind of question; the arms without the answer check, including how often an archived value is returned; the value check and choose a line (exploratory comparisons); question-blind and always-UNKNOWN rules; results by kind of source; a check of the references by Phi-4 14B; the share of numeric facts that disappear between versions in all scanned sections. All results are reported whatever their direction. Nothing changes after the hash. Infrastructure failures resume by request identifier; a returned reply is never retried.
