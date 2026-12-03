# Handoff for independent review (OpenAI Codex or a human)

No Codex, Gemini or Antigravity review has happened. Everything here was produced and self-checked by
Claude Code (`claude-sonnet-5-5`). Read `AGENTS.md` first.

## Architecture
One `Engine` shared by CLI, API and dashboard: `ingest → normalize → detect + contextual → temporal →
engine.decide → redact → storage`. Details: `ARCHITECTURE.md`. Key files: `src/voiceguard/engine.py`,
`temporal.py`, `detect.py`, `storage.py`, `ingest.py`, `redact.py`, `configs/policies.yaml`.

## Completed
Validation, 8 policies, rules, contextual model (REVIEW only), temporal invariants I1-I10, redaction,
idempotent SQLite store, bounded batch, CLI, API, dashboard, tests, benchmarks, evaluation, Graphify
graph, Dockerfile, CI workflow, documents.

## Results
- Tests: 139 passed, 0 failed; 94% coverage (`TEST_REPORT.md`).
- 100,000 calls: engine 299 calls/s, P50/P95/P99 2.9/4.9/21.0 ms; with SQLite 244 calls/s; 0 errors.
- Held-out (66, not blind), flagged view: precision 0.91, recall 0.95, F1 0.93; baseline 0.58/0.26/0.35.

## Reproduce
```powershell
py -3.12 scripts/run_demo.py
```
```powershell
.\.venv\Scripts\python.exe -m pytest --cov
```
```powershell
.\.venv\Scripts\python.exe -m voiceguard demo
```
```powershell
.\.venv\Scripts\python.exe -m voiceguard evaluate
```
```powershell
.\.venv\Scripts\python.exe -m voiceguard bench --sizes 100 1000 10000 100000
```
The benchmark takes about 20 minutes.

## Defects already found
11, in `AI_AUDIT_LOG.md`. Five came from the final self-audit: three reproduced false PASS results
(A7-A9) and two found by reading code (A10, A11).

## Please attack these
1. **False PASS hunting:** negation forms, acknowledgements after opt-out, disclosures phrased without
   digits or with number words, solicitations the lexicon misses, third-party phrasing.
2. `detect._negated`: an unrelated negation in the same comma segment suppresses a real request.
3. `redact.py` versus invariant I8: alphabetic secrets without a keyword connector.
4. `storage.py`: transaction and retry behaviour under multi-process load; hash chain claims.
5. Regex run time on adversarial input (the load-time guard is heuristic).
6. `api.py`: limits and authentication; there is no rate limiting.
7. Documentation claims against code.
8. Write a **blind** evaluation file (same compact format as `data/evaluation/heldout.jsonl`) without
   reading the policies, then `python -m voiceguard evaluate --data YOUR.jsonl --out out/blind.json`.
   Do not tune on it before reporting the result.

## Known limitations
English text only; narrow patterns; tiny model; synthetic non-blind evaluation; a known false positive (a loan amount in
a generic advert is treated as a disclosure);
trusted events are believed; single-node SQLite. Resubmitted duplicates are audited again before being
discarded, so they cost as much as new calls.

## Blockers
Commit author is the Git identity configured on this machine; the owner should confirm it before pushing.
Docker unverified; CI never run; not deployed; candidate details empty.
