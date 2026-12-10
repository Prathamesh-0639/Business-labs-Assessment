# Current evaluation status

## Automated checks in this prototype

Run `python -m unittest discover -s tests -v`. The tests use temporary SQLite databases and mocked Claude responses; they do not call the live model or claim production answer accuracy.

The suite currently checks:

- relevant article retrieval and replacement of updated index content;
- removal from search when a web article disappears;
- human answers becoming searchable and expert tasks closing;
- sitemap parsing, allowed-host checks, image alt text, and malformed XML;
- API escalation when evidence is missing;
- citations limited to retrieved sources and explicit missing-key errors;
- structured Claude responses, token usage, and abstention when no valid citation is returned.

## Not measured yet

No live question-answer quality, latency distribution, per-answer API cost, safety rate, or Gemini-versus-Claude comparison has been measured. Do not present test counts as answer-accuracy percentages. The current two demo articles are not a representative benchmark.

## Next evaluation work for the assessment

1. Prepare at least 20 held-out questions: direct lookups, paraphrases, multi-step questions, outdated/missing facts, image-dependent questions, and questions that must be refused/escalated.
2. Record expected source IDs and whether the correct behavior is answer or abstain.
3. Compare at least two eligible models on the same cases. Record correctness, citation precision, abstention quality, latency, token use, and measured cost; keep model versions and prompts fixed.
4. Add sync tests for interruption/retry and a daily schedule before claiming freshness.
5. Add separate eval sets for the Inbox Agent and Meeting-to-Scope before implementing or claiming those tasks.

The assessment brief asks for 20+ eval cases per task and model comparisons. This MVP does not yet satisfy those submission requirements.
