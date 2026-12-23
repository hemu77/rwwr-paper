# Plan: stronger prompts on the real documents
Private hash-committed plan, written before any request of this kind. Date: 2026-12-23 (UTC).

## Why
Two reviews of the draft named the same missing baseline: a better prompt might make readers abstain without any host policy. All earlier results on these 291 questions are known, and the questions are reused, so this is an exploratory comparison, not a confirmation.

## Requests
Documents, questions, record layout, grammar, server, readers (all seven) and scoring are those of plan 5. Two new prompts, each with both records and with the archive hidden:
- Strict: the earlier instruction, then: "A value that appears only in an archived record no longer applies. A similar value about something else is not an answer. If the current record does not state the requested fact, return UNKNOWN, even if you can guess the answer."
- Examples: the earlier instruction and four worked examples as earlier turns of the conversation, two with an answer (one changed, one kept) and two with UNKNOWN (one fact stated only in the archived record, one stated in neither). The examples are invented and use none of the test documents. With the archive hidden, the archived records are left out of the examples too.
The wording is fixed in core8.py. Nothing was tried on a model before the hash.

## Planned contrasts, for each reader, publisher-level sign-flip test, Holm over three
1. Strict prompt: both records with answer check minus current record with answer check, deleted facts.
2. Examples: the same contrast.
3. Current record with strict prompt and answer check minus both records with the earlier prompt and answer check, deleted facts.
No direction is predicted.

## Also reported
All kinds of fact and all questions for every condition, with and without the answer check. All results are reported whatever their direction. Nothing changes after the hash. Infrastructure failures resume by request identifier; a returned reply is never retried.
