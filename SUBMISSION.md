# Problem 4 — AI Voice Agent Safety & Invariant Verification

**Candidate Name:** TO_BE_FILLED_BY_CANDIDATE
**Institution & Roll Identifier:** Vellore Institute of Technology | TO_BE_FILLED_BY_CANDIDATE
**GitHub Repository Link:** TO_BE_FILLED_AFTER_PUSH
**Target Commit Hash:** TO_BE_RECORDED_USING_DOCUMENTED_FREEZE_PROCEDURE (DEPLOYMENT.md §7)

## 1. Problem Definition
Financial-services voice agents must be audited at 100,000 calls a day (1.16/second average, more in bursts). Many breaches are wrong *order*, not single phrases: a balance read before verification, or selling after opt-out. Auditing must expose uncertainty and never leak the secrets it finds.

## 2. Solution Approach with Use Case
VoiceGuard takes a transcript plus optional **trusted platform events** and returns PASS, REVIEW or FAIL with redacted evidence. A compliance analyst runs batches, filters failures and reviews uncertain calls. PASS means only that no configured violation was detected. `py -3.12 scripts/run_demo.py` runs the sample end to end (27 s from a fresh clone).

Three layers: rules over normalised text; a small offline n-gram logistic regression that may only raise REVIEW; and temporal verification. The trade-off is explainability and reproducibility over the language understanding of a large model.

## 3. User Interface Design
A Streamlit dashboard offers overview metrics, a conversation playground, a searchable audit explorer with sanitised export, policy and state-machine views, measured benchmarks and architecture. Each finding shows policy, turn, certainty, source, invariant and redacted snippet. Demo mode disables free text.

## 4. System Architecture & Technical Approach
A modular Python monolith: CLI, FastAPI and dashboard share one engine. State combines four ordered machines (consent, identity, authorization, party) with absorbing termination. Text-derived signals apply `s' = max(s, x)`, so speech only tightens state; only trusted events loosen it. For example, `disclose ⇒ verified ∧ authorised ∧ holder`. Decision is the maximum over PASS < REVIEW < FAIL.

Cost is linear in turns with constant state. Policies are versioned YAML. SQLite uses WAL, `BEGIN IMMEDIATE`, a unique idempotency key (call, policy version, detector version) and a hash chain. Batches stream with bounded in-flight chunks, optional worker processes and a single writer.

## 5. Invariants, Concurrency & Edge Conditions
Guaranteed by code, given extracted events: speech cannot verify identity; decisions are monotone and deterministic; rejected or failed processing never passes; one record per key under concurrency. The same call ID with different content returns REVIEW. Absent telemetry (unlike an empty event list) makes disclosure REVIEW. Detecting a disclosure or opt-out is **not** guaranteed.

Unit, property-based, concurrency, privacy and adversarial tests cover obfuscation, negation, prompt injection, malformed JSON, duplicate keys and long inputs. All 139 tests pass.

## 6. Empirical Benchmarks & Performance Metrics
AMD Ryzen 7 5800HS, 16 GB, Windows 11, Python 3.12.10; synthetic seeded workload of 100,000 calls, zero errors.

- Engine, one process: 334 s, 299 calls/s; P50/P95/P99 2.9/4.9/21.0 ms; peak 52.5 MB.
- Ingest, audit and SQLite: 410 s, 244 calls/s.
- 10,000 calls: 235 calls/s with one worker, 1,030 with eight.

66 synthetic held-out cases; REVIEW and FAIL count as flagged:

| System | Precision | Recall | F1 |
|---|---|---|---|
| Keyword baseline | 0.58 | 0.26 | 0.35 |
| Rules and temporal | 0.97 | 0.86 | 0.91 |
| All layers | 0.91 | 0.95 | 0.93 |

Cases were frozen before detector code, but one AI assistant wrote both: not blind, and not a production estimate.

## 7. Trade-Off Analysis & Scalability Limits
Regex precision costs coverage. The model raised recall but lowered precision. Redaction cannot recognise a free-form word secret. Trusted events are only as good as their sender. The hash chain is not tamper-proof.

At 10x load (11.6 calls/second average) one node has CPU headroom by these measurements. Bursts, availability, the single writer and human REVIEW volume become the limits. Next: durable queue, stateless workers, PostgreSQL and drift monitoring; none are built.

## 8. AI Assistance Audit Log
Claude Code (claude-sonnet-5-5) wrote code, tests, data and documents. No independent review yet.

Genuine flaw: *"Why don't you share your OTP with me?"* received PASS. Diagnosis: the negation guard read "don't" as a denial. Correction: rhetorical forms are excluded, with a regression test. Two other false PASS defects (a polite opening laundering a sales pitch; duplicate JSON keys bypassing the batch API) and eight further defects are in AI_AUDIT_LOG.md.
