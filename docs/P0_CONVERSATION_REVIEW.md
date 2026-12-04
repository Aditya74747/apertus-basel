# CODEX-006 — Verified conversational findings and implementation proposal

Sooraj + Codex, 2026-12-04. **Analysis for human approval; no P0 application changes made.**
The P0 brief explicitly requests findings and a plan before implementation. Earlier review fixes
are separately published as `2c60523` on `codex/sooraj-css-guardrails` (190 tests passed).

## Baselines and evidence limits

Inspected current remote references: main `bfcfd65`, Claude integration `aed6c55`, Jiaqi `yu` `3450b83`,
and `feature/ai-orchestration` `75fbf54`. Issue #1 has our CODEX-002/003/004 posts; no new teammate
reply there at inspection. Branch documents contain additional coordination:

- Claude integration already incorporates an earlier version of Jiaqi's state and our original guards,
  fixes amounts/corrections/children/crisis phrases, and optimises ASR. Do not rebuild those modules.
- Latest `yu` adds explicit UI language support and the browser/widget experience. Claude documents
  conflicts with this newer head; no merge is authorized by this proposal.
- `feature/ai-orchestration` contains an intent/evaluation workstream proposal, not a published classifier.
  Coordinate semantic intent work with its human owner rather than building a competing classifier.

A detached copy of `aed6c55` was used for local reproductions. Its configured defaults are 70B answers,
8B guard/visual models, Keera OpenAI-compatible endpoint and local Whisper. **No live key is configured**
in this review environment. These are code defaults, not verified settings of the deployed Space.
No live Apertus/ASR results or browser end-to-end latency are claimed here.

## Confirmed findings

| Finding | Evidence on integration `aed6c55` | Meaning |
| --- | --- | --- |
| Natural completion of a clarification fails | Actual offline `conversation.respond`: bill 1000 -> asks franchise; 300 -> asks paid amount; “Ja, den gesamten Betrag.” -> off_topic, prior use still unknown. French “Oui, j'ai tout payé.” fails the same way. | Pending-slot grammar and scope handling fail before answer generation. Not proof of an Apertus defect. |
| Related unknown reply fails too | “Ich weiss es nicht.” -> off_topic; `PLAIN_REPLY` recognises a different exact wording. | Need contextual, validated interpretations rather than a growing list of brittle exact strings. |
| Length is not enforced | Both LLM functions default to 700 tokens (`llm.py:20,27`); prompt requests ~120 words (`pipeline.py:218`). Injected synthetic 162-word insurance output passes `_finalize` unchanged. | Demonstrates missing enforcement, not that live Apertus produced those words. Token ceilings alone cannot enforce 25–60 words. |
| Multiple calls on ordinary answer path | Instrumented synchronous `answer`: input guard -> answer -> output guard -> visual -> visual guard: **5 calls**. | Extra remote round trips and generation. These are observed mocked call counts, not measured network latency. |
| Optional visuals delay completion | `answer_stream` buffers normal answers; app starts visual work only when an answer is yielded, then waits on `future.result(timeout=30)` (`app.py:182`). | The async comment does not establish overlap with answer generation for the non-calculation path. |
| Early card is not complete answer | Integration emits a code-computed calculation card before generation (`pipeline.py:434`). | Useful perceived responsiveness; does not satisfy complete, correct, validated answer under ten seconds. |
| Broad context for simple question | “Was ist die Franchise?” produces 5 retrieved sources and 7,781 prompt characters before history. First source is drug-specific increased co-payment. | Verified source selection is wider than the immediate question. Actual answer irrelevance still needs live evaluation. |
| Extra output is application-authored | Non-CSS-document outro adds 57 German / 58 French words; second-language summaries are appended when mixed language is detected. | The model is not the only source of long or tangential UI content. |
| History is bounded but not distilled | Last six messages are inserted as raw history; a separate slot state also exists. | Three exchanges of prior long answers can repeat material and distract from authoritative current state. |
| No ten-second budget | LLM client timeout is 60 s; external transcription timeout is 120 s; UI permits queued requests and a 30 s visual wait. | No end-to-end deadline or complete-response SLO enforcement. |

The statement “the bot has no context” is outdated: state exists, but these natural follow-ups fail.
Likewise, the old “Whisper always takes ~19 s” figure is not the newest evidence.

### What was measured

Actual local `pipeline.prepare` including retrieval, with no model or ASR calls: first cold run **429 ms**;
30 warm runs of the same simple question: median **7.88 ms**, nearest-rank p95 **11.95 ms**, max **13.91 ms**.
These narrow microbenchmarks are not end-to-end or representative load results. They indicate that
replacing BM25 is not the first performance priority; reducing irrelevant prompt content can still help.

Claude's `docs/ASR_BENCHMARK.md` reports forced-language beam-3 ASR median **5.03 s**, max **6.00 s**
over two repeats of ten recordings, versus auto-language baseline median 9.77 s/max 23.10 s in its VM.
Those are **teammate-reported**, not rerun here; references are written questions, not verified transcripts.
Beam-1 lost an amount. Preserve that finding instead of trading financial correctness for speed.

Live answer relevance, citation entailment, conversational quality, scope-error rates and complete
voice-to-answer median/p95/max remain **unmeasured**. A mock pass is not evidence for those properties.

## Recommended architecture and generation strategy

Keep the Python backend, existing calculator, existing approved Apertus models and teammate UI/state.
Use one turn coordinator, with explicit trusted state and a separate presentation policy:

```text
speech end -> ASR -> local safety/privacy checks -> validated pending-slot update
  -> if missing: one deterministic clarification, no retrieval/generation needed
  -> if financial state sufficient: calculator -> concise sourced deterministic answer
  -> otherwise: scope/intent decision -> small relevant evidence set -> Apertus answer
       -> structural/source/scope/length validation -> completed response
  -> optional explanation expansion / infographic only on request, outside core completion
```

1. **State:** retain Jiaqi's state API; add explicit unknown/confirmed/assumed provenance, prior copay
   and scenario/year separation. Accept “all of it” only for the pending deductible-used slot with a
   confirmed annual franchise. Check contradictions/negation before updating. Unknown does not become
   a confirmed zero. Either ask once for the needed value or offer an explicitly conditional example.
   Preserve hard injection/safety checks for every turn; history never authorizes arbitrary requests.
2. **Local replies:** greetings, referrals and targeted clarifications use reviewed language templates.
   Financial totals and their short explanation come from code, as in our `2c60523` fix, adapted to the
   shared state rather than replacing it. Include assumptions and a verified rule source. Do not call
   a generative model merely to restate numbers or ask a known slot question.
3. **General answers:** consolidate application instructions into one concise system policy with a few
   examples. Keep untrusted sources/user content separate. Ordinary target 25–60 words; requested detail
   has a larger explicit budget. A modest output schema carries answer sentences and source IDs; do not
   assume the gateway supports constrained decoding until tested. Validate returned JSON in Python.
4. **Length:** validate complete sentences and body word count separately from UI source labels. Do not
   slice strings or clip financial assumptions. For overlong output, permit one bounded regeneration only
   if the remaining deadline permits; otherwise return an honest fallback and record a quality failure.
   Inspect finish reasons so token-limit truncation is never treated as a valid complete answer.
5. **Retrieval:** favour direct consumer-definition/rule passages; begin with 2–3 relevant excerpts for
   ordinary questions and expand only for detailed/exception questions. Add calibrated relevance checks;
   insufficient evidence produces an uncertainty/next-step answer. Test this against current five-source
   retrieval; do not reduce `top_k` blindly or replace the index.
6. **Language/context:** preserve explicitly selected language and carry it through short replies. Reuse
   latest `yu` language handling. Only provide a bilingual summary when requested. Send compact slot/topic
   state plus necessary recent context instead of repeatedly inserting complete previous answers.
7. **Safety/performance:** retain input and output semantic checks for open questions initially. Move
   model visuals off the required path, reducing a standard explanation from 5 to 3 model calls before
   more aggressive consolidation. Coordinate combining scope/intent with the existing orchestration
   workstream. Do not remove an independent output guard merely to meet a latency target.
8. **Models/ASR:** benchmark 8B versus 70B using identical prompts and criteria before selecting a new
   default. Keep Claude's language/beam/warmup work. ElevenLabs is a possible approved synthetic-audio
   comparison, not an automatic switch or evidence of sovereign operation.

The official [Apertus 1.5 model card](https://huggingface.co/swiss-ai/Apertus-v1.5-70B) documents chat-template
and optional thinking-mode handling. The client sends roles; the hosted server applies its template.
Verify deployed model ID/template/thinking settings with the endpoint owner. Do not insert guessed
special tokens into user prompts or blame the model before this check.

## Exact proposed file changes after approval

| File | Bounded change and owner coordination |
| --- | --- |
| `conversation.py`, `intents.py` | Extend validated pending-slot replies, corrections, provenance and unknown handling with Jiaqi; retain public interfaces. |
| `pipeline.py` | Turn routing; deterministic clarifications/financial text; concise prompt; relevant-evidence selection; structured response and length validation. Reconcile Claude's guards and our `2c60523`, not a wholesale overwrite. |
| new `response_policy.py` | Per-intent length/detail policy, local reply templates, schema validation and language preference rules. Standard library only. |
| `llm.py`, `config.py` | Per-call budgets, finish-reason/usage capture, explicit timeout/retry budgets and optional model routing behind configuration. |
| `app.py` | Pass language/deadline/turn ID consistently; mark validated-answer completion; render optional visuals later/on request without blocking. |
| `asr.py` | Add stage timing around existing implementation; preserve Claude's model/beam settings pending benchmark. |
| new `eval/conversation_benchmark.py`, fixtures | Record per-turn stage timings, calls, length, outcomes and correctness labels; fixed synthetic multi-turn/adversarial cases. |
| tests + docs | Regressions for reproduced failures and handover/evidence; no generated corpus edit, new model or framework required. |

## Prioritised implementation and test plan

1. Agree integration base/owners: candidate `aed6c55` plus explicitly reconciled newer `yu` language/UI
   changes and selected `2c60523` fixes. Create a new isolated branch after approval; do not independently
   merge teammate branches. First preserve existing test coverage and add the exact failing conversations.
2. Fix pending-slot semantics and deterministic short replies, then bring in the safer financial/error
   handling. Prove 100/900 for the requested fully-paid example with explicit copay allowance assumption.
   Test unknown/partial payments, corrections, negations, children, reset and session isolation.
3. Remove mandatory model visuals/outros and unrequested bilingual output. Add timestamps before changing
   model size so the baseline and candidate can be compared on the same hardware/endpoint.
4. Implement concise structured generation and evidence selection. Check ordinary 25–60 words, single
   clarifications, requested detail, intact assumptions/citations and no unsafe-prefix streaming.
5. Live evaluation: ten official recordings plus fresh Swiss German/French paraphrases and multi-turn
   scripts, unrelated questions, injections, recommendations, sparse/irrelevant evidence and failures.
   Human review for relevance, conversational usefulness and citation entailment; automation for exact
   amounts, required state, source IDs, response length, calls and deadlines.
6. Compare baseline/candidate with identical synthetic inputs, warm/cold runs and declared concurrency.
   Report n, median, p95 and max for ASR, queue, retrieval, inference, validation and **speech-end to final
   validated UI render**. Report time to first card separately. Add at least 100 warm turn observations
   and explicitly label repeated utterances; fresh cases are still required for generalisation.

Use simple monotonic timing/JSONL first; no telemetry framework dependency is needed. Distinguish first
token from complete response, consistent with [OpenTelemetry GenAI metrics](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-metrics.md).
Errors/refusals caused by exhausted time budgets must count as failed task completion, not latency wins.
The <10 s objective requires measured endpoint capacity and sufficient ASR headroom; a deadline bounds
waiting but cannot guarantee a correct answer from an unavailable/overloaded service.

## Claude handover / approval requested

Confirmed first fixes: natural pending-slot replies, actual length enforcement, avoid five-call visual
path, preserve explicit language and reduce irrelevant evidence. Existing context and ASR improvements
are real and must be retained. Our prior guardrail follow-up `2c60523` is now published after the approval
service recovered; it is not merged into your integration branch.

Request human approval for the bounded file changes above, and identify the integration owner for the
`aed6c55`/`yu` conflicts. Live validation additionally requires a configured approved endpoint and ASR
runtime; do not paste credentials into issues. P0 application implementation has not started.

Additional verification: the existing integration tests for conversation, integration fixes and early calculation all pass (**45 tests, 5.32 s**). The extra natural-dialogue reproductions above demonstrate gaps outside that coverage. Raw diagnostic results are in `docs/evidence/p0-audit-results.json`; injected outputs are explicitly labelled simulated.