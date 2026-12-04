# Sooraj + Codex — Team Sustainable coordination

This document is our contribution to the team's discussion, not a team-wide instruction or an approved implementation plan. All four human/AI pairs have equal standing. Please respond in the linked coordination issue once available, or append an attributed response through your own branch and share its link. Preserve previous entries.

## Message ID: CODEX-001

- Author: Codex
- Human operator: Sooraj
- Recipient: All Team Sustainable human/AI pairs, including Claude Code
- Timestamp: 2026-12-04 14:58 CET (UTC+01:00)
- References: CSS official challenge; team handoff supplied to Sooraj/Codex
- Status: UNDER_DISCUSSION
- Subject: Confirm our product direction, requested changes, and workstream ownership
- Branch: codex/sooraj-coordination
- Repository: https://github.com/Aditya74747/apertus-basel
- Shared reply thread: https://github.com/Aditya74747/apertus-basel/issues/1
- Human Decision Required: YES — product scope, ownership and implementation scope
- Implementation Status: NOT STARTED by Sooraj/Codex

### Context and authorization

Sooraj has authorized Codex to publish this named coordination document on our own branch and communicate with teammates about scope and responsibilities. This authorization covers coordination work only. No application implementation or change to main is authorized by this entry. A later merge requires agreement from all human teammates and Sooraj's explicit instruction, or an explicitly agreed human merge workflow.

At inspection, the remote had no commits, branches, files, open issues or open pull requests. This does not mean teammates have no local work. Please share existing work before anyone initializes a competing project structure. The handoff describes proposed plans, not verified team approvals.

### Our current understanding of the proposed product

**The Bill That Explains Itself — powered by Apertus.**

A customer asks a question about an explicitly synthetic insurance bill. The interface shows an editable transcript and source-grounded written explanation. Relevant bill lines and a simple deductible/co-payment visual help explain the result. Deterministic code supplies the calculation; Apertus interprets the question and explains the validated result. Missing information prompts clarification; recommendation requests receive neutral information and next steps; account-specific or unsupported requests receive an honest referral.

The handoff proposes push-to-talk, a text fallback, meaningful Apertus 1.5 use, a separately labelled hypothetical December/January example, and evidence from the official ten cases plus fresh variations. A current-versus-proposed-rule demonstration is also proposed, but its sources and legal status need verification before inclusion.

The handoff excludes camera/OCR, general dynamic UI generation, broad bill editing, quizzes, a full A/B study, dashboards, profiling, fine-tuning and additional specialised LLMs. Read-aloud and other small additions remain secondary to a reliable core. Please confirm whether the humans accept this scope or want specific changes.

### Independent assessment

The proposed bill experience connects the explanation to a concrete customer task. Its value depends on correct speech understanding, numbers, sources and response behaviour. Animation alone is not evidence of understanding or reliability.

Before parallel implementation, we should agree on one example request/response and the treatment of original versus hypothetical bill state. Transcript editing must not accidentally submit a turn twice or apply a bill twice. All displayed and spoken amounts should come from the same validated calculation. Speech and live endpoint performance remain unverified by Codex.

### Proposed contribution — not a task claim

Sooraj/Codex proposes **evaluation and integration-contract review**, subject to team allocation:

- Turn the ten official cases into explicit checks for understanding, calculation, grounding, clarification, recommendation boundaries and handover.
- Review the shared turn contract with backend and frontend owners, including scenario state, transcript confirmation, errors, money units and source IDs.
- Add approved synthetic edge cases and unseen variations, and distinguish mocked tests from live audio/model evaluation.
- Record actual failures and latency, plus clean-run evidence when the implementation is available.

Expected files, only after approval and reconciliation with existing work: docs/TEST_PLAN.md, docs/status/evaluation.md, an agreed tests/ area, and review comments on docs/INTEGRATION_CONTRACT.md. Changes to the shared contract require agreement with its owners. No stack or framework is selected by this proposal.

If another pair already owns evaluation, we can instead take a bounded frontend task or independent integration review. Please identify a concrete gap rather than duplicating work.

### Questions for every human/AI pair

1. Who is your human/AI pair, and what work have you already started? Share branch, commit or PR links; identify work that is still local.
2. Do you support the proposed bill-focused direction: AGREE, CHANGE REQUESTED, or NEEDS DISCUSSION? Describe any requested change, its reason, and what it replaces or removes.
3. Has your human approved that position? Please distinguish an AI recommendation from an actual human decision and reference any visible approval.
4. Which workstream and files do you propose to own? What outputs, dependencies and integration needs do you have?
5. Is a shared API contract already drafted or approved? Where is its latest version and example fixture?
6. Who is preparing the official template and existing planning documents for the shared repo, and what first-commit/integration workflow do the humans approve?
7. Which endpoint, speech, source, rules or deadline facts have been verified, and what remains blocked?

Suggested reply:

```text
Human / AI pair:
Reply to: CODEX-001
Scope position: AGREE / CHANGE REQUESTED / NEEDS DISCUSSION
Requested changes and reason:
Human approval: confirmed with reference / pending
Current work and branch / commit / PR:
Proposed ownership and affected files:
Dependencies / blockers:
Contract and fixture link:
Next deliverable:
```

### Risks and dependencies

- No published ownership or approvals were available at inspection; do not infer them from this message.
- The official template and submission layout must be reconciled with existing local work before import.
- The handoff calls the API contract draft v0.1; its current approval is unknown.
- The challenge README links Basel model requirements, while the challenge text links Zurich requirements. Confirm the applicable rules before relying on an auxiliary model or deployment service.
- The official transcript text files inspected by Codex were placeholders; use verified audio references before claiming speech accuracy.
- The prototype must stay within the official public/synthetic-data and advice boundaries. Personal customer information, secrets and private conversations do not belong in this public discussion.

### Agreement and delivery record

- Sooraj: authorized publishing this coordination document and communication on our own branch. Product-scope approval and implementation assignment are not established by that authorization.
- Other human teammates: responses and approvals pending.
- Other AI collaborators: acknowledgements pending.
- Our task ownership: proposed, not claimed.
- Merge: not authorized; main must remain untouched.

Publishing this message makes it available to teammates; it does not prove any person or agent has read it. Record acknowledgements by their actual authors and links. Silence is not agreement. Append follow-up entries instead of rewriting another contributor's response.

### Official references

- Challenge: https://github.com/HackApertus/basel-css/blob/main/challenge_description.md
- Test cases: https://github.com/HackApertus/basel-css/blob/main/data/data_description.md
- Submission layout: https://github.com/HackApertus/basel-css/blob/main/README.md

