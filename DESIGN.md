# Design notes

## Problem and chosen slice

Consultants lose time looking up product facts and drafting repetitive answers. The first useful building block is a knowledge service that can answer from a source, show its evidence, and hand uncertain questions to a person. This repository implements that Task 1 slice only; it is not the complete three-task capstone.

## Flow

```text
Public sitemap
  -> capped, polite article fetch
  -> SQLite documents + FTS5 index
  -> retrieve relevant passages
  -> Claude structured tool response
  -> validate cited IDs against retrieved sources
  -> answer with links OR create human task
  -> expert answer stored in the same index

Browser UI <-> FastAPI endpoints <-> KnowledgeStore
```

The browser and any future agent use the same REST API. Task 2 and Task 3 are not implemented, but can call `/api/ask` rather than duplicating retrieval logic.

## Why these choices

- **Python + FastAPI:** meets the Knowledge Brain language requirement and exposes a simple, typed HTTP contract.
- **SQLite FTS5:** no external database service is needed for a local prototype; ranking and indexing are inspectable. This is lexical RAG, not semantic/vector retrieval.
- **Structured model output:** Claude tool use or Gemini JSON output returns `can_answer`, `answer`, and source IDs. The server rejects citations that were not among the retrieved sources.
- **Human handoff:** weak retrieval and model abstention create an open task. A verified answer is stored atomically with closing that task.
- **Capped sync:** a sync reads the full sitemap, then fetches only a limited number of new/changed article pages. Articles missing from a successfully read sitemap are deactivated.

## Trust and failure behavior

Retrieved page text is treated as reference data, not instructions. An answer must cite a retrieved source; unsupported questions are sent to a human. Missing keys and Claude API errors return explicit HTTP errors rather than invented answers. The sync UI reports pages that need retry.

## Deliberately dropped

This time-boxed learning MVP does not include daily scheduling, resumable checkpoints, image OCR/vision, vector embeddings, a TypeScript Inbox Agent, meeting-to-scope agents, production authentication, or deployment. The article parser indexes image alt text only. These gaps should be stated in a demo and addressed in later increments.

## Model decision

The app supports Gemini for local prototyping and Claude for the assessment requirement. The sample `.env.example` selects Gemini; set `LLM_PROVIDER=anthropic` to use Claude. No live model comparison has been run, so there is no evidence here to claim one provider is more accurate, faster, or cheaper. A proper assessment submission still needs measured comparisons and representative eval cases.
