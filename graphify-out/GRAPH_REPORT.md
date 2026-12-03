# Graph Report - yubi-challenge-voiceguard  (2026-12-03)

## Corpus Check
- cluster-only mode — file stats not available

## Summary
- 483 nodes · 1188 edges · 17 communities (15 shown, 2 thin omitted)
- Extraction: 89% EXTRACTED · 11% INFERRED · 0% AMBIGUOUS · INFERRED: 134 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `aadd5a7b`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Community 0
- Community 1
- Community 2
- Community 3
- Community 4
- Community 5
- Community 6
- Community 7
- Community 8
- Community 9
- Community 10
- Community 11
- Community 12
- Community 13
- Community 14
- Community 15
- Community 16

## God Nodes (most connected - your core abstractions)
1. `Store` - 42 edges
2. `Engine` - 32 edges
3. `run_batch()` - 23 edges
4. `create_app()` - 22 edges
5. `AuditResult` - 19 edges
6. `IngestError` - 18 edges
7. `iter_file()` - 17 edges
8. `run_demo()` - 17 edges
9. `main()` - 16 edges
10. `sha256()` - 16 edges

## Surprising Connections (you probably didn't know these)
- `test_termination_is_absorbing()` --uses--> `EventType`  [INFERRED]
  tests/unit/test_core.py → src/voiceguard/models.py
- `test_obfuscated_secret_never_reaches_storage()` --uses--> `Store`  [INFERRED]
  tests/adversarial/test_independent_audit.py → src/voiceguard/storage.py
- `test_benchmark_smoke()` --calls--> `main()`  [INFERRED]
  tests/integration/test_pipeline.py → src/voiceguard/cli.py
- `test_cli()` --calls--> `main()`  [INFERRED]
  tests/integration/test_pipeline.py → src/voiceguard/cli.py
- `conversations()` --uses--> `EventType`  [INFERRED]
  tests/property/test_invariants.py → src/voiceguard/models.py

## Import Cycles
- None detected.

## Communities (17 total, 2 thin omitted)

### Community 0 - "Community 0"
Cohesion: 0.06
Nodes (31): decide(), add(), _fingerprint(), merge(), Certainty, Conversation, Decision, Event (+23 more)

### Community 1 - "Community 1"
Cohesion: 0.10
Nodes (15): run(), export_audits(), main(), _parser(), decode_utf8(), IngestError, iter_file(), loads() (+7 more)

### Community 2 - "Community 2"
Cohesion: 0.09
Nodes (21): Classifier, default_classifier(), features(), read_examples(), _softmax(), threshold_report(), _affirmed(), analyse_turn() (+13 more)

### Community 3 - "Community 3"
Cohesion: 0.12
Nodes (23): run(), run_demo(), Store, test_chain_checks_query_columns_and_policy_index(), test_sqlite_batch_rolls_back_on_failure(), payload(), test_api_batch_and_errors(), test_api_flow() (+15 more)

### Community 4 - "Community 4"
Cohesion: 0.06
Nodes (23): payload(), create_app(), audit(), audit_batch(), work(), work(), authorise_events(), lifespan() (+15 more)

### Community 5 - "Community 5"
Cohesion: 0.06
Nodes (35): contextual, review_threshold, fragments, credential, money, number, request, lexicons (+27 more)

### Community 6 - "Community 6"
Cohesion: 0.12
Nodes (13): main(), bench_engine(), bench_pipeline(), cpu_name(), environment(), peak_memory_mb(), _percentiles(), render() (+5 more)

### Community 7 - "Community 7"
Cohesion: 0.08
Nodes (27): runs-on, steps, timeout-minutes, PYTHONUTF8, jobs, docker, test, os (+19 more)

### Community 8 - "Community 8"
Cohesion: 0.11
Nodes (13): _binary(), evaluate(), keyword_baseline(), load_cases(), score(), compact_to_payload(), generate(), audit() (+5 more)

### Community 9 - "Community 9"
Cohesion: 0.10
Nodes (17): parse_policies(), PolicyError, build(), policy_text(), test_ascii_fast_path_matches_the_general_path(), test_defaults_do_not_change_payload_hash(), test_invalid_input_is_rejected_never_passed(), test_invalid_policy_configuration_is_rejected() (+9 more)

### Community 10 - "Community 10"
Cohesion: 0.21
Nodes (11): conversations(), reference_state(), test_i1_disclosure_needs_prior_verification_and_authorization(), test_i2_solicitation_after_opt_out_always_fails(), test_i3_prohibited_action_after_termination_is_flagged(), test_i4_more_evidence_never_lowers_a_decision(), test_i5_i10_arbitrary_input_never_passes_or_raises(), test_i6_determinism_and_i8_no_digits_in_evidence() (+3 more)

### Community 11 - "Community 11"
Cohesion: 0.20
Nodes (8): as_conflict(), _audit_chunk(), audit_stream(), _chunks(), _init_worker(), run_batch(), Engine, AuditResult

### Community 12 - "Community 12"
Cohesion: 0.27
Nodes (13): audit_table(), engine(), page_about(), page_benchmarks(), page_explorer(), page_overview(), page_playground(), page_policies() (+5 more)

### Community 13 - "Community 13"
Cohesion: 0.16
Nodes (5): test_negation_and_warnings_pass(), test_obfuscated_credential_requests(), test_pathological_text_stays_fast(), test_polite_opening_cannot_launder_a_pitch_after_opt_out(), test_rhetorical_negation_is_still_a_request()

### Community 14 - "Community 14"
Cohesion: 0.14
Nodes (3): app(), test_demo_mode_ignores_private_database(), test_page_renders()

## Knowledge Gaps
- **1 isolated node(s):** `voiceguard`
  These have ≤1 connection - possible missing edges. (Counts symbols only; 165 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **2 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Engine` connect `Community 11` to `Community 0`, `Community 1`, `Community 2`, `Community 3`, `Community 4`, `Community 6`, `Community 8`, `Community 9`, `Community 12`, `Community 14`?**
  _High betweenness centrality (0.056) - this node is a cross-community bridge._
- **Are the 19 inferred relationships involving `Store` (e.g. with `store()` and `_store()`) actually correct?**
  _`Store` has 19 INFERRED edges - model-reasoned connections that need verification._
- **What connects `voiceguard` to the rest of the system?**
  _1 weakly-connected nodes found - possible missing edges._
- **Should `Community 0` be split into smaller, more focused modules?**
  _Cohesion score 0.061072261072261075 - nodes in this community are weakly interconnected._
- **Why does `Store` connect `Community 3` to `Community 0`, `Community 1`, `Community 4`, `Community 6`, `Community 11`, `Community 12`, `Community 14`?**
  _High betweenness centrality (0.052) - this node is a cross-community bridge._
- **Are the 11 inferred relationships involving `Engine` (e.g. with `engine()` and `run()`) actually correct?**
  _`Engine` has 11 INFERRED edges - model-reasoned connections that need verification._
- **Should `Community 1` be split into smaller, more focused modules?**
  _Cohesion score 0.09565217391304348 - nodes in this community are weakly interconnected._