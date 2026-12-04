# CSS-only assistant guardrails — Sooraj + Codex

User-authorized implementation on `codex/sooraj-css-guardrails`, based on main `52f6c0b`.
This is a review branch, not a deployment or a claim of complete jailbreak prevention.

## Scope

Allow Swiss basic health insurance explanations, CSS/myCSS service navigation, synthetic bills,
clarifications and backend-calculated insurance cost-sharing. Refuse general arithmetic, coding
(including CSS stylesheets), unrelated content, mixed insurance/unrelated tasks, instruction overrides,
medical/legal advice and personal insurance recommendations. Existing emergency and private-account
handover paths remain fixed responses. No model gets tools, credentials or account access.

The trusted calculator remains responsible for arithmetic. Saying "CSS" or attaching a PDF does not
authorize an unrelated request. Plain-text and transcribed audio requests enter the same pipeline.

## Request and response flow

```mermaid
flowchart TD
    A[Text / ASR transcript] --> B[Normalize screening copy: Unicode and invisible characters]
    B --> C[Existing emergency and medical checks]
    C --> D[Injection / unrelated-task / size checks]
    D --> E[Local personal-data handover]
    E --> F[Apertus scope classifier: exact enum, fail closed]
    F --> G[Screen document text and metadata]
    G --> H[Retrieve and discard suspicious source chunks and metadata]
    H --> I[Trusted system policy + JSON-encoded untrusted context]
    I --> J[Apertus answer generation, buffered]
    J --> K[Output patterns, citation IDs, source URLs and semantic scope check]
    K --> L[Validated answer or fixed refusal]
    H --> M[Infographic generation with same policy and output gate]
```

Every denial branch terminates generation and returns a fixed localized response. The source filter
returns a fixed unsupported-answer next step when all retrieved material is rejected. Classifier
timeouts, exceptions, unexpected labels and extra text are denial, not permission. Only exact
`VERSICHERUNG` admits a live request. Its system message is separate from JSON-encoded user data;
the complete bounded request is classified, rather than the old first 500 characters.

In offline mode no generative model is called. Existing insurance keyword rules support deterministic
examples; that offline acceptance is not proof of the live semantic classifier's accuracy.

## Implemented controls

- `scope_policy.py`: shared scope policy, Unicode NFKC/invisible-character normalization, multilingual
  known override patterns, unrelated-task patterns, bounded input/output and generated URL/citation checks.
- `guardrails.py`: preserves existing safety priority, removes blanket document/insurance-keyword bypass
  in live mode, separates classifier policy/data and requires exact labels. Requests recognized as private
  account handover do not go to that classifier.
- `pipeline.py`: screens documents and retrieved content (including metadata), hardens answer prompts,
  buffers generated text, validates outputs before exposing them, and gates model-generated infographics.
  A rejected answer clears sources, calculation, bill, suggestions and pending model visual content.
- `tests/test_scope_security.py`: offline attack/benign regression tests, mock classifier failures,
  indirect injection, official cases and no-leak streaming checks.

The gate checks cited IDs exist and URLs match retrieved source URLs. It does **not** prove that each
claim is entailed by a source or that every generated number is correct. Full factual/numeric validation
remains separate work; insurance calculations themselves continue to use the existing backend.

## Tradeoffs and integration

Buffering replaces progressive token display for generated answers. Users see the result only after
validation. Each live answer normally adds an input and output classifier call; generated infographics
also get an output check. Measure end-to-end latency on the actual Apertus endpoint before merging.
An unavailable classifier refuses requests; this intentionally favors scope containment over availability.
Conservative patterns can reject benign quoted attacks or requests mentioning programming/fiction.

Jiaqi's `yu` branch modifies pipeline/conversation state. Integration must call these guards before
accepting history, apply the same policy to each new turn, and revalidate answers before storing them.
This branch does not merge or overwrite Jiaqi's state implementation. Numeric-only follow-ups need
trusted pending-slot context from that owner; never bypass scope checks merely because history exists.

The PDF gate is after local extraction. It does not authorize real customer uploads. ASR happens before
these text guards; text filtering cannot undo external transmission of audio. Hosting, speech-provider
approval, upload/HTTP limits, per-session rate limits and secure retention remain deployment concerns.
The model has no execution tools, and retrieved text is never executed by these changes.

## Validation and release gate

Run `uv run pytest` and `uv run css-voicebot eval`. The latter is intent-label accuracy only.
With an approved synthetic-data endpoint configured, run `uv run css-voicebot eval --answers`, manually
inspect every answer and exercise the adversarial prompts in the new test file against live Apertus.
Record model/version, commit, false refusals, bypasses and latency. Include Swiss German/French voice,
mixed requests, clean/injected sample documents, both synchronous and UI paths, and repeated turns.
Live results must be reported separately from mocked/offline regressions. No live endpoint is configured
in this worktree at implementation time; no API key was copied or committed.

Prompt injection is not solved by regex, a system prompt or a second LLM. The layered approach follows
[OWASP's prompt-injection prevention guidance](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html).
Novel obfuscations, semantic classifier mistakes and adversarial retrieved content remain possible.
Human review and live adversarial evaluation are required before merging/deploying.

## Review follow-up — CODEX-005 (2026-12-04)

The user authorized adjustments after GUARDRAIL_REVIEW.md. These changes supersede the corresponding implementation descriptions above:

- Crisis patterns cover the supplied German, Swiss German, French and Italian misses. The semantic guard can also return KRISE, routed to the existing fixed crisis response. This is broader coverage, not exhaustive crisis detection.
- `calculation_input.py` conservatively reads explicit partial deductible use and age, validates deductible choices, and asks a targeted clarification for conflicting corrections, unsupported/unclear prior payments, negative amounts or invalid age/deductible combinations. No conversation state is added. A prior co-payment mentioned in the request currently asks for clarification rather than guessing its allocation.
- Financial response text (including recognised sample bills) is now rendered directly from `CostSplit` in German/French with an actual retrieved citation, explicit assumptions and existing UI source cards. It does not call the answer LLM. This avoids the reported generated-number substitution rather than pretending a numeric whitelist proves correctness. Insurance interpretation and general explanations still use Apertus; the live input scope guard remains active.
- The capped explanation now separates the nominal ten-percent amount from the actual capped payment. Child cap selection uses the explicit age/child signal. Source checked: https://www.bag.admin.ch/en/health-insurance-co-payment-for-persons-resident-in-switzerland (under-18 cap and standard deductible); elective choices: https://www.bag.admin.ch/en/health-insurance-optional-deductibles . Unknown age retains the existing adult example convention; this is not a real account calculation.
- Local output patterns reject known personal-recommendation and medication-dosage wording. They do not prove arbitrary prose is medically or financially correct; the semantic gate and live adversarial review are still required.
- Explicit name-introduction, birth-date-label and email patterns trigger a local privacy response BEFORE model calls. We reject these inputs rather than claiming reliable anonymisation. Unlabelled names, unknown formats, audio already transmitted and UI-side history are not solved by these patterns.
- Topic patterns no longer reject football, story/Geschichte or German Rezept merely for appearing in an insurance question. Explicit story-writing/sports-result requests remain outside scope; the live classifier judges complete requests.
- Classifier outages/malformed replies and answer generation failures return `technical_error`, with no partial model text shown. They no longer claim the user's question was off-topic. The UI has an explicit technical-error badge.
- Future HF deployment configuration defaults to Whisper and packages faster-whisper; an ElevenLabs key is no longer required or uploaded by the deployment helper. This does NOT alter the existing Space. Browser audio still reaches the hosting server; local ASR on HF is not sovereign hosting. Local-model download, memory and latency need deployment-owner testing before rollout.

### Boundaries and pending work

The fetched main is now `bfcfd65` with Aditya's newer photo/UI work; this review branch remains based on `52f6c0b`. No main changes, deployment, teammate merge or rebase were performed. Integration must reconcile the pipeline/document changes and Jiaqi's state implementation.

The CHF 400 proposal corpus addition from review item 12 is intentionally not bundled with these security fixes. It requires a source/date review and the repository's scraper/curation rebuild workflow; generated knowledge files were not edited. No claim about a proposed rule becoming law is introduced.

Live Apertus, ASR, classifier false-positive rates and deployment performance remain unverified: this worktree has no live key. Keep this branch in review until the team runs approved live synthetic cases. Offline tests cannot certify demo readiness.