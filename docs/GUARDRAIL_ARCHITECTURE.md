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
