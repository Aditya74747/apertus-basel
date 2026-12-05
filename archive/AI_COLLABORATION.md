# AI Collaboration — Assigned Workstreams

**Project:** Team Sustainable / CSS Voicebot, Hack Apertus Basel 2026  
**Branch:** `feature/ai-orchestration`  
**Date:** 2026-12-04  
**Status:** Four assigned workstreams; coordinate shared files and interfaces with the responsible teammates before implementation.
**Submission deadline:** December 5, 2026, 14:30 CET

## Shared objective

Deliver a working, safe and measurable voicebot that explains publicly documented Swiss basic health-insurance topics, especially Franchise and Selbstbehalt, with clear sources. Prioritise safety, measurable quality improvements, sovereign deployability and end-to-end functionality.

The challenge requires Apertus 1.5, prohibits real customer and confidential CSS data, and does not permit individual medical, legal or insurance advice or recommendations. Use only public or synthetic test data; document external services and model/data provenance. Keep established product decisions and the template layout intact unless the team explicitly decides otherwise.

## Assigned workstreams

### 1. AI Safety and Guardrails

- Prevent medical, financial and personalised insurance advice while allowing legitimate factual explanations and deterministic calculations.
- Strengthen input and output validation; keep safety decisions explicit and fail safely on invalid or uncertain results.
- Preserve safety routing before retrieval or any LLM call. Model output must never override a safety decision.
- Add adversarial and multilingual regression tests, including cases that distinguish safe factual information from advice.
- Keep personal, health and other sensitive data out of prompts, tests, logs and external services.

### 2. Contextual Follow-up Questions

- Improve the existing suggestions module rather than adding a parallel follow-up system.
- Use available conversation context to make follow-ups relevant and useful.
- Prevent unsafe, advice-seeking or repetitive suggestions; preserve the option to ask one focused clarification when required.
- Coordinate any conversation-state or shared pipeline changes with their owners, and test that suggestions do not change the answer's safety classification.

### 3. Dataset Analysis and Model Enhancement

- Audit the existing curated insurance knowledge base and identify suitable material for retrieval, training and evaluation.
- Check source authority, quality, provenance, coverage, freshness and applicable licences before proposing reuse.
- Do not overwrite or hand-edit the existing knowledge base. Keep analysis and proposed datasets separate; coordinate any later curation or publication through the established scraper workflow.
- Do not use real customer data or confidential CSS material. Keep synthetic examples clearly labelled as examples, not rules.
- Report evidence and limitations; do not claim a model or dataset improvement without a comparable evaluation.

### 4. Synthetic Speech and Dialect Enhancement

- Evaluate Swiss German dialects and French, documenting dialect coverage and recognition limitations.
- Investigate synthetic audio augmentation using data and models whose provenance and licences permit the intended use.
- Preserve official CSS recordings as held-out evaluation data; do not use them to train, tune or generate augmentation for the evaluated system.
- Benchmark existing ASR models on the same held-out evaluation before considering fine-tuning.
- Prefer local, open and sovereign-compatible components; document any external processing and use only permitted public or synthetic data with external services.

## Shared engineering rules

- Keep arithmetic in `calculator.py`; the LLM may explain computed steps but must not calculate or invent amounts.
- Keep hard safety and personal-data routes ahead of retrieval and LLM calls.
- Validate model-generated or parsed values before they can affect routing, calculation, suggestions or user-visible output. Unknown or ambiguous information stays unknown and should trigger clarification or referral, not assumption.
- Preserve official sources and visible uncertainty. Never repeat a source's recommendation as advice.
- Retain existing tests and evaluation fixtures as regression baselines. Separate intent, answer quality and ASR measurements; disclose dataset size and limitations.
- Coordinate before editing shared modules or changing interfaces. Make focused changes, record measured results, and raise unresolved ownership questions rather than silently taking over another teammate's work.
- Never commit secrets, real customer/health data, or unapproved external-service credentials. Do not commit or push to `main`; integrate through reviewed changes.
- Keep the required repository/template layout. Update the team log when implementation work is authorized and completed.

## Current environment and baseline

Snapshot supplied for this assignment (2026-12-04):

- Branch: `feature/ai-orchestration`; latest team changes merged.
- Python 3.12.10; uv 0.13.13; project dependencies installed.
- User-reported pre-change baseline: 201 automated tests passed.
- Historical post-review baseline: 247 tests passed. Current implementation verification: 260 tests passed with test-wide offline LLM settings; tests for configured-model behavior use mocks. Runs use `.venv\Scripts\python.exe -m pytest -q` because `uv` is not on the PowerShell `PATH`; no packages were installed.
- Separate perfect-transcript experiment: 8/11 passed. This is not an ASR result and should remain distinct from audio-based measurements.
- Known issues to coordinate with the responsible teammate: Swiss German number extraction, partially exhausted deductibles, and spoken self-correction.

Re-run relevant checks on the same fixtures and environment when measuring a change. Do not claim a baseline result that has not been run or independently verified.

## Coordination and retained decisions

- Existing rule-based intent routing remains a regression baseline; do not replace safety routes with model classification.
- Preserve deterministic calculator behavior and clarify when required inputs (including the remaining deductible) are unknown.
- The curated knowledge base is an existing shared asset. Its analysis is in scope; changing or publishing it requires coordination and the established build/publish process.
- Use the team-approved Apertus deployment and fixed organiser environment variable names: `LLM_NAME`, `LLM_BASE_URL`, `LLM_API_KEY`. Never expose keys.
- Shared project context and hard requirements: `AGENTS.md`; progress and open tasks: `docs/progress.md`; system layout: `docs/architecture.md`; official requirements: `challenge_description.md`.
- Team coordination: https://github.com/Aditya74747/apertus-basel/issues/1

## Decision and evidence log

- 2026-12-04: The four workstreams and current environment/baseline in this document were supplied by the team for coordination. No application code, dependencies, datasets or evaluation fixtures were changed as part of recording the assignments.
- 2026-12-04: With team authorization, the initial privacy changes added identifier screening before LLM classification, health-text generalization and numeric follow-up bounds; the later entry below records refinements to health handling and deductible tiers. Emergency routing and code-based calculations remain covered by regressions. At that stage, the full suite had 214 passes and one optional SOCKS warning; no dependencies, secrets, commits or branches changed. Remaining limitation: pattern-based privacy checks cannot identify every name or sensitive detail, and external ASR can receive audio before transcript screening.
- 2026-12-04: Targeted review fixes restore priority for emergency, poisoning and self-harm responses over personal-data referrals; reject unsupported adult/child deductible follow-up tiers using the calculator's constants; exempt currency-labelled amounts through CHF 1,000,000 from numeric identifier screening; and route first-person health disclosures to a fixed privacy response while preserving general coverage questions. Added mocked semantic-output regressions for treatment, dosage and personal insurance recommendations, alongside a neutral factual explanation. Full suite: 247 passed, one optional SOCKS warning; no dependencies, secrets, commits or branches changed. Output advice protection remains model-dependent; local privacy patterns may miss disclosures.
- 2026-12-04: Fixed semantic guardrail error handling so API failures and invalid labels are distinct from genuine off-topic decisions; technical unavailability now fails closed with a user-facing technical fallback rather than an off-topic refusal. Blank guard/visual model overrides inherit `LLM_NAME`; UI startup performs an optional, non-blocking model-list check, with no extra per-turn inference. Added mocked regressions and test-wide offline isolation; full suite: 260 passed. The local `.env` was not accessed or edited after file access was denied, and live end-to-end verification remains open. No dependencies, secrets, commits, pushes or merges.
- 2026-12-05: The approved integration on `integration/ai-orchestration-yu` keeps the web assistant additive beside Gradio/photo support, retains Whisper as the default ASR, and combines the conversation state/calculation safeguards with privacy-safe prompts and retrieval. Rejected or sensitive turns are excluded from summary transcripts; summary output is screened with a local fallback, audio is read in bounded chunks, and franchise suggestions use known adult/child context or stay neutral when unknown. Italian/English technical replies are complete. Targeted integration regressions: 124 passed; full suite: 283 passed (one optional PySocks warning); offline intent evaluation: 10/10. Tests ran with dotenv loading disabled, API credentials blank, and model/service behavior mocked; no `.env` access or external ASR, LLM or TTS calls. Dependencies required by the existing manifests were installed only in the validation interpreter, with no manifest changes. Local privacy screening remains pattern-based; live provider integration was intentionally not tested.
- Earlier classifier proposal and personal API smoke-test notes are superseded as the primary assignment by the four workstreams above. Any classifier experiment must still follow the shared safety, validation and evaluation rules.
