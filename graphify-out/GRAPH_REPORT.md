# Graph Report - yubi-challenge-voiceguard  (2026-12-03)

## Corpus Check
- cluster-only mode — file stats not available

## Summary
- 440 nodes · 1070 edges · 14 communities (12 shown, 2 thin omitted)
- Extraction: 87% EXTRACTED · 13% INFERRED · 0% AMBIGUOUS · INFERRED: 142 edges (avg confidence: 0.9)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `b915e1af`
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

## God Nodes (most connected - your core abstractions)
1. `Engine` - 40 edges
2. `Store` - 38 edges
3. `create_app()` - 22 edges
4. `AuditResult` - 21 edges
5. `run_batch()` - 21 edges
6. `run_demo()` - 17 edges
7. `iter_file()` - 17 edges
8. `main()` - 16 edges
9. `run()` - 16 edges
10. `policies` - 16 edges

## Surprising Connections (you probably didn't know these)
- `test_termination_is_absorbing()` --uses--> `EventType`  [INFERRED]
  tests/unit/test_core.py → src/voiceguard/models.py
- `store()` --calls--> `Store`  [INFERRED]
  dashboard/app.py → src/voiceguard/storage.py
- `engine()` --calls--> `Engine`  [INFERRED]
  dashboard/app.py → src/voiceguard/engine.py
- `engine()` --uses--> `Engine`  [INFERRED]
  tests/conftest.py → src/voiceguard/engine.py
- `test_policy_edit_changes_version_and_behaviour()` --uses--> `Engine`  [INFERRED]
  tests/unit/test_core.py → src/voiceguard/engine.py

## Import Cycles
- None detected.

## Communities (14 total, 2 thin omitted)

### Community 0 - "Community 0"
Cohesion: 0.07
Nodes (31): as_conflict(), _audit_chunk(), audit_stream(), _chunks(), _init_worker(), run_batch(), export_audits(), main() (+23 more)

### Community 1 - "Community 1"
Cohesion: 0.07
Nodes (32): decide(), Engine, add(), merge(), Certainty, Conversation, Decision, Event (+24 more)

### Community 2 - "Community 2"
Cohesion: 0.09
Nodes (19): Classifier, default_classifier(), features(), read_examples(), _softmax(), threshold_report(), _affirmed(), analyse_turn() (+11 more)

### Community 3 - "Community 3"
Cohesion: 0.12
Nodes (21): audit_table(), engine(), page_about(), page_benchmarks(), page_explorer(), page_overview(), page_playground(), page_policies() (+13 more)

### Community 4 - "Community 4"
Cohesion: 0.06
Nodes (35): contextual, review_threshold, fragments, credential, money, number, request, lexicons (+27 more)

### Community 5 - "Community 5"
Cohesion: 0.09
Nodes (15): _binary(), evaluate(), keyword_baseline(), leakage(), load_cases(), score(), compact_to_payload(), generate() (+7 more)

### Community 6 - "Community 6"
Cohesion: 0.08
Nodes (7): test_negation_and_warnings_pass(), test_obfuscated_credential_requests(), test_pathological_text_stays_fast(), test_polite_opening_cannot_launder_a_pitch_after_opt_out(), test_rhetorical_negation_is_still_a_request(), app(), test_page_renders()

### Community 7 - "Community 7"
Cohesion: 0.08
Nodes (27): runs-on, steps, timeout-minutes, PYTHONUTF8, jobs, docker, test, os (+19 more)

### Community 8 - "Community 8"
Cohesion: 0.15
Nodes (12): bench_engine(), bench_pipeline(), cpu_name(), environment(), peak_memory_mb(), _percentiles(), render(), run() (+4 more)

### Community 9 - "Community 9"
Cohesion: 0.11
Nodes (16): parse_policies(), PolicyError, build(), policy_text(), test_ascii_fast_path_matches_the_general_path(), test_defaults_do_not_change_payload_hash(), test_invalid_input_is_rejected_never_passed(), test_invalid_policy_configuration_is_rejected() (+8 more)

### Community 10 - "Community 10"
Cohesion: 0.11
Nodes (9): create_app(), audit(), audit_batch(), work(), work(), lifespan(), _read_json(), client() (+1 more)

### Community 11 - "Community 11"
Cohesion: 0.20
Nodes (11): conversations(), reference_state(), test_i1_disclosure_needs_prior_verification_and_authorization(), test_i2_solicitation_after_opt_out_always_fails(), test_i3_prohibited_action_after_termination_is_flagged(), test_i4_more_evidence_never_lowers_a_decision(), test_i5_i10_arbitrary_input_never_passes_or_raises(), test_i6_determinism_and_i8_no_digits_in_evidence() (+3 more)

## Knowledge Gaps
- **1 isolated node(s):** `voiceguard`
  These have ≤1 connection - possible missing edges. (Counts symbols only; 154 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **2 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Engine` connect `Community 1` to `Community 0`, `Community 2`, `Community 3`, `Community 5`, `Community 8`, `Community 9`, `Community 10`?**
  _High betweenness centrality (0.078) - this node is a cross-community bridge._
- **Are the 19 inferred relationships involving `Engine` (e.g. with `engine()` and `run_batch()`) actually correct?**
  _`Engine` has 19 INFERRED edges - model-reasoned connections that need verification._
- **What connects `voiceguard` to the rest of the system?**
  _1 weakly-connected nodes found - possible missing edges._
- **Should `Community 0` be split into smaller, more focused modules?**
  _Cohesion score 0.07283702213279677 - nodes in this community are weakly interconnected._
- **Why does `Store` connect `Community 0` to `Community 8`, `Community 1`, `Community 10`, `Community 3`?**
  _High betweenness centrality (0.047) - this node is a cross-community bridge._
- **Are the 15 inferred relationships involving `Store` (e.g. with `store()` and `run_batch()`) actually correct?**
  _`Store` has 15 INFERRED edges - model-reasoned connections that need verification._
- **Should `Community 1` be split into smaller, more focused modules?**
  _Cohesion score 0.06625258799171843 - nodes in this community are weakly interconnected._