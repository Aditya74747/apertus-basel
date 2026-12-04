# AI Collaboration — Intent Recognition & Evaluation

**Project:** Team Sustainable / CSS Voicebot, Hack Apertus Basel 2026  
**Branch:** `feature/ai-orchestration`  
**Contributors:** Human branch owner + ChatGPT  
**Date:** 2026-12-04  
**Status:** Proposed workstream; human owner has requested continuation. Team-wide ownership and integration approval remain pending.

## Objective
Improve semantic understanding of unseen Swiss German and French insurance questions, while preserving existing safety routing, deterministic calculations, grounded answers and the myCSS prototype. Demonstrate measurable improvement over the rule-based baseline rather than adding a second knowledge base.

## Verified repository baseline
Inspected branch `feature/ai-orchestration`, based on main commit `52f6c0b500a9976c290399a71a9f89af891cfee6`.
- `src/css_voicebot/intents.py`: rule-based `classify(question) -> Intent`; fields `name`, `franchise`, `bill`, `amounts`, `franchise_exhausted`.
- `src/css_voicebot/pipeline.py`: `prepare()` orchestrates safety, retrieval, calculation and generation; existing fixed safety/personal-data paths must remain before any new model call.
- `src/css_voicebot/llm.py`: existing OpenAI-compatible `chat()` client, with optional model argument.
- `docs/progress.md`: explicitly lists Apertus JSON classification and paraphrase evaluation as open tasks. Reports 10/10 known intent cases, not independently reproduced by us.
- `eval/test_questions.jsonl`: existing evaluation fixture; retain unchanged as regression baseline.
- Other teammates already work on knowledge retrieval, UI, safety and conversation state. Coordinate before touching shared modules.

## Scope and ownership proposal
1. Baseline: run existing tests and evaluation; record commit, configuration and actual results.
2. Create a separate set of approximately 30 unseen synthetic text paraphrases spanning Basel, Bern, Valais, Central Switzerland and French, with expected intent and critical entities. Have dialect speakers review wording when possible. Text tests do not measure ASR.
3. Implement a small optional Apertus classifier using the existing client and approved model endpoint. Prefer 8B for the classification experiment; measure latency and quality before choosing a default.
4. Validate strict JSON, allowed intents, field types and supported amounts; unknown values stay unknown. Reject hallucinated or contradictory values. Preserve existing recommendation, medical, emergency and personal-data routes. Do not send sensitive input to the new classifier.
5. Use conservative fallback on unavailable endpoint, malformed output or ambiguity. Do not let a fallback authorize calculation when required information is missing. Never let model output override deterministic safety decisions.
6. Compare baseline vs candidate on the same held-out cases, report intent accuracy, critical entity correctness, false-safe/unsafe routing, fallback rate and latency. Separately review complete answers and citations against V1–V6 where applicable. No claim of speech recognition accuracy without audio tests.

## Proposed interface (not approved or implemented)
Keep the existing `Intent` dataclass and `classify()` baseline stable. Candidate classifier returns validated intent/slots or an explicit failure; the policy layer decides the final route. Existing names: `explain`, `calculate`, `clarify`, `guardrail_recommendation`, `refer_personal_data`. Model suggestions cannot bypass hard safety routes. Coordinate with the conversation-state owner before adding or merging slots. Annual deductible is not the same as remaining deductible; do not silently assume previous payments are zero. Equal bill and deductible amounts must be a regression case. Use existing calculator only under its verified assumptions.

## Proposed files
- `src/css_voicebot/intent_classifier.py` — isolated experimental classifier
- `eval/intent_paraphrases.jsonl` — synthetic held-out evaluation cases
- `tests/test_intent_classifier.py` — mocked validation, failure and safety regressions
- `eval/intent_benchmark.py` — baseline/candidate comparison (adapt to existing CLI conventions after review)
- `docs/AI_COLLABORATION.md` or root `AI_COLLABORATION.md` — this workstream record
- Shared `pipeline.py` integration only after coordination with its owners; no independent rewrite.
- Append factual results to `docs/progress.md` at task completion per `AGENTS.md`.

## Acceptance criteria
- Existing tests and official intent evaluation do not regress.
- Safety and personal-data regression fixtures never reach the new model call.
- Invalid JSON, timeout, unsupported label and ambiguous amounts produce controlled behavior.
- New paraphrase results are compared fairly; improvement is measured, not assumed.
- Report full response quality separately from intent accuracy; show actual latency and limitations.
- No secrets, real customer records or unapproved services. No changes to main; integration via reviewed PR.

## Timebox and judging value
Target first baseline + fixtures in 45–60 min, classifier + mocked tests in 60–90 min, live comparison/integration review in 45–60 min. Estimates only. If integration is blocked or quality/latency regress, deliver benchmark evidence and keep existing router. Improves Meaningful Use of AI, Technical Depth, Value and Feasibility; replaces duplicate knowledge-base development and optional UI features, not mandatory speech or source grounding.

## Coordination / open decisions
- Confirm no other teammate is implementing the classifier or owning the same evaluation files.
- Confirm shared API/slot contract with backend and conversation-state owners.
- Use team-approved Keera configuration if authorized; personal Public AI setup is not proof of sovereign deployment. Never publish keys.
- Team discussion: https://github.com/Aditya74747/apertus-basel/issues/1
- Repository rules: `AGENTS.md`; progress: `docs/progress.md`; official brief: `challenge_description.md`.

## Decision and evidence log
- 2026-12-04: Personal Apertus API smoke tests succeeded (Public AI 8B; not team deployment benchmark).
- 2026-12-04: User confirmed local branch tracks `origin/feature/ai-orchestration`, working tree clean at `52f6c0b`.
- 2026-12-04: ChatGPT inspected existing router, pipeline, model client and progress log. No application code edited, no tests executed, no benchmark claims made. Proposed workstream recorded; team approval pending.
