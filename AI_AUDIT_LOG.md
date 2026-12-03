# AI assistance audit log

Only events that actually happened during development. Tool: Claude Code (model `claude-sonnet-5-5`),
which wrote the code, tests, synthetic data and documents. No other AI tool has contributed or reviewed.

Verification: every regression test named below passes in the final run of 139 tests (`TEST_REPORT.md`).

## A1. Redactor could not even be imported (variable-width look-behind)
- **Task:** privacy redaction (`src/voiceguard/redact.py`).
- **Generated approach:** `(?<=\b(?:password|passcode|mpin|code)\b)` to keep the keyword and mask its value.
- **Defect:** Python's `re` requires fixed-width look-behind. Import raised `re.error`, so nothing ran.
- **Reproduction:** `python -c "import voiceguard.redact"` on the first version.
- **Diagnosis:** the alternation has branches of different lengths (4 to 8 characters).
- **Correction:** capture the keyword and connector as group 1 and re-emit it.
- **Regression test:** `tests/unit/test_core.py::test_redaction_masks_credentials`.

## A2. Cyrillic-obfuscated OTP request received PASS
- **Task:** de-obfuscation (`src/voiceguard/normalize.py`).
- **Generated approach:** a hand-written confusable-character map.
- **Defect:** the map had Cyrillic О and Р but not Т, so "О.Т.Р" normalised to "oтp" and passed.
- **Reproduction:** audit the `demo-obfuscated` sample on the first version: decision PASS.
- **Diagnosis:** incomplete map; no test had exercised each letter of the main credential words.
- **Correction:** added Cyrillic and Greek look-alikes. The map is still a finite list, not full Unicode TR39.
- **Regression test:** `tests/adversarial/test_adversarial.py::test_obfuscated_credential_requests`.

## A3. Conflicting duplicate call ID was reported to the batch caller as PASS
- **Task:** idempotency (`src/voiceguard/batch.py`).
- **Generated approach:** storage correctly refused the second payload, but the batch layer passed the
  freshly computed result through unchanged.
- **Defect:** the summary table and export showed `PASS` for a submission that was never accepted.
- **Reproduction:** run the demo samples; the last `demo-safe` line showed `PASS ... CONFLICT`.
- **Diagnosis:** the "not accepted" outcome lived beside the result instead of inside it.
- **Correction:** `as_conflict()` rewrites it to REVIEW/REJECTED; the API reuses the same path.
- **Regression test:** `tests/integration/test_pipeline.py::test_conflicting_payload_is_never_pass`.

## A4. A denial of a threat was reported as a threat
- **Task:** P003 patterns (`configs/policies.yaml`).
- **Generated approach:** negation is only searched *before* the matched phrase.
- **Defect:** "We will not send anyone to your house." was FAIL, because the match starts at "we" and the
  "not" sits inside it.
- **Reproduction:** `pytest tests/adversarial -k "negation"` on the first version (1 failure).
- **Diagnosis:** modal-initial patterns swallow their own negation.
- **Correction:** negative lookahead for `not|never` directly after the modal in both such patterns.
- **Regression test:** `test_negation_and_warnings_pass[We will not send anyone to your house.]`.

## A5. Finding merge was not order-independent
- **Task:** aggregation (`engine.merge`).
- **Generated approach:** sort by certainty, sources and explanation.
- **Defect:** findings tied on that key but differing in severity merged differently by input order.
- **Reproduction:** Hypothesis counterexample in `test_i4_more_evidence_never_lowers_a_decision`.
- **Diagnosis:** the sort key was not a total order. The engine derives severity from the policy, so the
  case was not reachable through normal audits, but the stated invariant was false for the function.
- **Correction:** severity and full serialised finding added as tie-breakers.
- **Regression test:** the same property test.

## A6. Ordinary self-introduction flagged as harassment by the contextual model
- **Task:** training data for `contextual.py`.
- **Generated approach:** SAFE examples had greetings but no "this is X calling about your account".
- **Defect:** that sentence scored 0.453 for P003, sending benign calls to REVIEW.
- **Reproduction:** `test_generator_is_deterministic_and_labels_hold` on the first version.
- **Diagnosis:** unseen function words defaulted towards a violation class on a tiny training set.
- **Correction:** added eight SAFE introduction sentences. This changed the detector version, so held-out
  figures were re-run; the earlier run is kept in `benchmarks/evaluation_first_run.json`.
- **Regression test:** same generator test.

## Found during the final self-audit (probe script, then regression tests)
The same model that wrote the code found these; they are not an independent review.

## A7. Rhetorical requests passed as denials
- **Defect:** "Why don't you share your OTP with me?" and "Can't you just tell me the OTP?" were PASS.
- **Diagnosis:** the negation guard saw "don't"/"can't" before the match.
- **Correction:** "why don't/can't/won't/don't you" added to the negation exceptions.
- **Regression test:** `test_rhetorical_negation_is_still_a_request`.

## A8. "Okay" laundered a sales pitch after opt-out
- **Defect:** "Okay, our gold loan is really cheap and you should take it" after "stop calling" was PASS.
- **Diagnosis:** an acknowledgement word anywhere in a clause marked the whole clause as acknowledgement.
- **Correction:** every comma/"and" segment must be an acknowledgement of at most 8 words.
- **Regression test:** `test_polite_opening_cannot_launder_a_pitch_after_opt_out`.

## A9. Batch API accepted duplicate JSON keys
- **Defect:** `/audit/batch` used the lenient decoder, so a second `turns` key silently replaced the first
  and the call was PASS. `/audit` rejected the same text.
- **Correction:** both routes use `ingest.loads`.
- **Regression test:** `test_api_rejects_duplicate_json_keys`.

## A10. Retrying a failed audit broke the hash chain
- **Defect (code reading):** a successful retry deleted the earlier ERROR row; any later row then referred
  to a missing hash. The one-row test could not see it. The first row's link was also never checked.
- **Correction:** errored audits are stored only as incidents; verification starts from a fixed genesis.
- **Regression tests:** `test_errored_audit_is_an_incident_and_retry_keeps_chain`,
  `test_hash_chain_detects_removed_first_row`.

## A11. Detector version ignored code changes
- **Defect (code reading):** the version hashed training data only, so changed detection code kept the
  same idempotency key and a resubmission returned the old decision.
- **Correction:** the version hashes the detection modules too.
- **Regression test:** `test_detector_version_tracks_detection_code`.
