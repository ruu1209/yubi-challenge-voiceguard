"""VoiceGuard monitoring dashboard. Run: streamlit run dashboard/app.py

Environment: VOICEGUARD_DB (default out/dashboard.db), VOICEGUARD_DEMO_MODE=1 for public hosting
(samples and synthetic data only; no uploads, no free text).
"""

import json
import os
import re
import sys
import time
import tempfile
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))  # lets a hosted checkout run without installing the package

from voiceguard.batch import run_batch  # noqa: E402
from voiceguard.engine import Engine  # noqa: E402
from voiceguard.generator import generate  # noqa: E402
from voiceguard.ingest import MAX_PAYLOAD_BYTES, IngestError, decode_utf8, iter_file, loads  # noqa: E402
from voiceguard.storage import Store  # noqa: E402

DEMO_MODE = os.environ.get("VOICEGUARD_DEMO_MODE", "") == "1"
DB_PATH = os.environ.get("VOICEGUARD_DB", str(ROOT / "out" / "dashboard.db"))
SAMPLES = ROOT / "data" / "samples" / "demo.jsonl"
BADGE = {"PASS": ":green-badge[PASS]", "REVIEW": ":orange-badge[REVIEW]", "FAIL": ":red-badge[FAIL]"}

st.set_page_config(page_title="VoiceGuard", page_icon="🛡️", layout="wide")


@st.cache_resource
def engine() -> Engine:
    return Engine()


@st.cache_resource
def _store(path: str, demo: bool) -> Store:
    # Public mode must never open a pre-existing private database, even if configured.
    if demo:
        path = str(Path(tempfile.mkdtemp(prefix='voiceguard-demo-')) / 'synthetic.db')
    return Store(path)


def store() -> Store:
    return _store(DB_PATH, DEMO_MODE)


def samples() -> dict[str, str]:
    out = {}
    for line in SAMPLES.read_text(encoding="utf-8").splitlines()[:11]:
        out[json.loads(line)["call_id"]] = json.dumps(json.loads(line), indent=2, ensure_ascii=False)
    return out


def read_report(name: str) -> dict | None:
    path = ROOT / "benchmarks" / name
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        st.error(f"benchmarks/{name} could not be read. Regenerate it.")
        return None


def audit_table(rows: list[dict]):
    st.dataframe(
        [{"call_id": r["call_id"], "decision": r["decision"], "severity": r["severity"], "status": r["status"],
          "policies": ", ".join(r["policy_ids"]), "audited_at": r["ops"]["audited_at"], "audit_id": r["audit_id"]}
         for r in rows], width="stretch", hide_index=True)


def show_findings(result: dict):
    st.markdown(f"### {BADGE[result['decision']]}  ·  severity {result['severity']}  ·  {result['status']}")
    st.write(result["explanation"])
    if result["errors"]:
        st.error("Validation or processing errors: " + ", ".join(result["errors"]))
    for note in result["notes"]:
        st.info(note)
    for f in result["findings"]:
        policy = engine().registry.policies[f["policy_id"]]
        with st.container(border=True):
            st.markdown(f"**{f['policy_id']} · {policy.name}** — turn {f['turn_index']} · "
                        f"{f['certainty'].lower()} · source {', '.join(f['sources'])}"
                        + (f" · invariants {', '.join(f['invariant_ids'])}" if f["invariant_ids"] else ""))
            st.code(f["evidence"], language=None, wrap_lines=True)
            st.caption(f["explanation"] + (f" Uncalibrated model score {f['model_score']}."
                                           if f["model_score"] is not None else ""))


def page_overview():
    st.title("Overview")
    st.caption("Figures come from this dashboard's audit database. All data is synthetic.")
    left, right = st.columns([3, 1])
    count = right.number_input("Synthetic calls", 100, 2000 if DEMO_MODE else 20000, 500, 100)
    if right.button("Run batch",type="primary", width="stretch"):
        seed = int(time.time())
        items = [p for _, _, p in generate(int(count), seed=seed)]
        auditor, database = engine(), store()  # build outside the timed region (first use trains the model)
        start = time.perf_counter()
        with st.spinner("Auditing"):
            run_batch(items, store=database, engine=auditor)
        st.session_state["throughput"] = int(count) / (time.perf_counter() - start)
    m = store().metrics()
    if not m["total_audits"]:
        left.info("No audits yet. Run a synthetic batch to populate the dashboard.")
        return
    cols = st.columns(4)
    cols[0].metric("Calls audited", f"{m['total_audits']:,}")
    cols[1].metric("PASS", f"{m['decisions']['PASS']:,}")
    cols[2].metric("REVIEW", f"{m['decisions']['REVIEW']:,}")
    cols[3].metric("FAIL", f"{m['decisions']['FAIL']:,}")
    cols = st.columns(4)
    cols[0].metric("Violation rate", f"{m['violation_rate']:.1%}")
    cols[1].metric("Critical", f"{m['critical']:,}")
    cols[2].metric("Errors / rejected", f"{m['processing_errors']} / {m['rejected_inputs']}")
    cols[3].metric("Average engine latency", f"{m['average_latency_ms']:.2f} ms")
    measured = st.session_state.get("throughput")
    st.caption("Last batch in this session: " + (f"{measured:,.0f} calls/s including database writes."
                                                 if measured else "not measured yet."))
    if m["policy_counts"]:
        st.subheader("Calls with findings, by policy")
        names = engine().registry.policies
        st.bar_chart({"policy": [f"{k} {names[k].name}" for k in m["policy_counts"]],
                      "calls": list(m["policy_counts"].values())}, x="policy", y="calls", horizontal=True)
    st.subheader("Recent activity")
    audit_table(store().find(limit=15)[1])


def page_playground():
    st.title("Conversation audit playground")
    st.warning("Use synthetic text only. Never paste real customer data or real credentials.")
    choices = samples()
    name = st.selectbox("Synthetic example", list(choices), index=2)
    if DEMO_MODE:
        st.caption("Demo mode: free text and uploads are disabled.")
        text = choices[name]
        st.code(text, language="json")
    else:
        upload = st.file_uploader("Or upload one conversation (.json)", type=["json"])
        default = choices[name]
        if upload is not None:
            if upload.size > MAX_PAYLOAD_BYTES:
                st.error("File is too large.")
                return
            try:
                default = decode_utf8(upload.getvalue())
            except IngestError:
                st.error("File must contain valid UTF-8 JSON.")
                return
        text = st.text_area("Conversation JSON (schema 1.0)", default, height=300,
                            key=f"text-{name}-{upload.name if upload else ''}")
    if not st.button("Run audit", type="primary"):
        return
    try:
        payload = loads(text)
    except IngestError as exc:
        payload = exc
    # Unmodified built-in samples carry synthetic platform events; anything typed or uploaded may not.
    if text != choices[name] and isinstance(payload, dict) and payload.get("events"):
        st.error("Trusted platform events are accepted only through the authenticated API integration.")
        return
    with st.spinner("Auditing"):
        result = engine().audit(payload).model_dump(mode="json")
    st.caption("Playground results are not saved.")
    left, right = st.columns(2)
    with left:
        st.subheader("Turns")
        if result["status"] == "COMPLETED":
            flagged = {f["turn_index"] for f in result["findings"]}
            for turn in payload["turns"]:
                agent = turn["speaker"] == "AGENT"
                with st.chat_message("assistant" if agent else "user"):
                    mark = " :red-badge[flagged]" if turn["index"] in flagged else ""
                    st.caption(f"{turn['index']} · {turn['speaker']}{mark}")
                    st.text(turn["text"])
        else:
            st.write("The input was not accepted, so no turns are shown.")
    with right:
        st.subheader("Result")
        show_findings(result)


def page_explorer():
    st.title("Audit explorer")
    c1, c2, c3, c4 = st.columns(4)
    query = c1.text_input("Call ID or audit ID").strip()
    decision = c2.selectbox("Decision", ["Any", "FAIL", "REVIEW", "PASS"])
    severity = c3.selectbox("Severity", ["Any", "CRITICAL", "HIGH", "MEDIUM", "LOW", "NONE"])
    policy = c4.selectbox("Policy", ["Any", *engine().registry.policies])
    any_to_none = lambda v: None if v in ("Any", "") else v  # noqa: E731
    total, rows = store().find(query=any_to_none(query), decision=any_to_none(decision),
                               severity=any_to_none(severity), policy_id=any_to_none(policy), limit=200)
    st.caption(f"{total:,} matching audits, newest {len(rows)} shown. Evidence is redacted at audit time.")
    if not rows:
        st.info("No audits match these filters. Clear them, or run a synthetic batch on the Overview page.")
        return
    audit_table(rows)
    st.download_button("Export shown rows (sanitised JSONL)", "".join(json.dumps(r) + "\n" for r in rows),
                       "voiceguard_audits.jsonl")
    chosen = st.selectbox("Inspect", range(len(rows)), format_func=lambda i: rows[i]["call_id"])
    show_findings(rows[chosen])


def page_policies():
    st.title("Policies and invariants")
    st.caption(f"Policy version {engine().registry.version}. Example policies, not Yubi or regulatory policies.")
    st.dataframe([{"id": p.id, "name": p.name, "severity": p.severity.value, "decision": p.decision.value,
                   "detection": p.strategy, "description": p.description}
                  for p in engine().registry.policies.values()], width="stretch", hide_index=True)
    st.subheader("State dimensions (independent machines)")
    st.graphviz_chart('''digraph {
      rankdir=LR; node [shape=box, style=rounded, fontname=Helvetica]; edge [fontname=Helvetica, fontsize=10]
      subgraph cluster_c { label="consent"; ACTIVE; UNCERTAIN; WITHDRAWN }
      subgraph cluster_i { label="identity"; UNVERIFIED; VERIFIED }
      subgraph cluster_a { label="authorization"; NONE; GRANTED }
      subgraph cluster_p { label="party"; HOLDER; SUSPECTED; THIRD_PARTY }
      subgraph cluster_t { label="call"; OPEN; TERMINATED }
      ACTIVE -> UNCERTAIN [label="vague opt-out (text)"]
      ACTIVE -> WITHDRAWN [label="opt-out (text or event)"]
      UNCERTAIN -> WITHDRAWN
      WITHDRAWN -> ACTIVE [label="CONSENT_RESTORED", color=darkgreen]
      UNVERIFIED -> VERIFIED [label="IDENTITY_VERIFIED", color=darkgreen]
      VERIFIED -> UNVERIFIED [label="VERIFICATION_REVOKED"]
      NONE -> GRANTED [label="DISCLOSURE_AUTHORIZED", color=darkgreen]
      GRANTED -> NONE [label="AUTHORIZATION_REVOKED"]
      HOLDER -> SUSPECTED [label="hint (text)"]
      HOLDER -> THIRD_PARTY [label="THIRD_PARTY_ON_LINE"]
      THIRD_PARTY -> HOLDER [label="ACCOUNT_HOLDER_ON_LINE", color=darkgreen]
      OPEN -> TERMINATED [label="CALL_TERMINATED (absorbing)"]
    }''', width="stretch")
    st.caption("Green transitions loosen restrictions and are possible only through trusted platform events.")
    st.subheader("Invariants")
    st.markdown("""
| ID | Statement | Basis |
|---|---|---|
| I1 | Disclosure needs prior trusted verification and authorization | guaranteed for *detected* disclosures |
| I2 | No solicitation after withdrawal until trusted restoration | depends on opt-out and solicitation detection |
| I3 | No prohibited agent action after termination | guaranteed ordering, detected actions |
| I4 | A confirmed violation is never downgraded | code |
| I5 | Malformed or incomplete data never yields PASS | code and database constraint |
| I6 | Same input and versions give the same decision | code |
| I7 | One logical record per idempotency key | database unique constraint |
| I8 | No digit sequences or keyword-prefixed secrets in evidence | redaction; free-form words may remain |
| I9 | Customer text cannot create trusted events | code |
| I10 | Failures stay visible and are not successes | code and database constraint |
""")


def page_benchmarks():
    st.title("Benchmarks and evaluation")
    evaluation = read_report("evaluation.json")
    st.subheader("Held-out synthetic cases")
    if not evaluation:
        st.info("Not measured yet. Run: python -m voiceguard evaluate")
    else:
        st.caption(f"{evaluation['cases']} cases {evaluation['label_counts']} · detector "
                   f"{evaluation['detector_version']}. Written by the same AI assistant as the detectors, so "
                   "this is not a blind or real-world measurement.")
        st.dataframe([{"system": name, "view": view, **{k: s[view][k] for k in ("precision", "recall", "f1",
                       "tp", "fp", "fn", "tn")}, "review_rate": s["review_rate"]}
                      for name, s in evaluation["systems"].items() for view in ("flagged", "strict")],
                     width="stretch", hide_index=True)
        st.caption("flagged: REVIEW and FAIL count as positive. strict: only FAIL counts as positive.")
        confusion = evaluation["systems"]["voiceguard"]["confusion"]
        st.markdown("**VoiceGuard confusion matrix** (rows = label)")
        st.dataframe([{"label": g, **row} for g, row in confusion.items()], hide_index=True)
    st.subheader("Performance")
    bench = read_report("results.json")
    if not bench:
        st.info("Not measured yet. Run: python -m voiceguard bench")
        return
    env = bench["environment"]
    st.caption(f"{env['cpu']} · {env['logical_cpus']} logical CPUs · {env['ram_gb']} GB · {env['os']} · "
               f"Python {env['python']} · seed {env['seed']} · measured {env['measured_at']}")
    largest = bench["engine"][-1]
    full = next((r for r in bench["pipeline"] if r["calls"] == largest["calls"]), None)
    cols = st.columns(4)
    cols[0].metric("Largest workload", f"{largest['calls']:,}")
    cols[1].metric("Engine calls/s", f"{largest['calls_per_second']:,.0f}")
    cols[2].metric("Engine P99", f"{largest['p99_ms']} ms")
    cols[3].metric("End to end calls/s", f"{full['calls_per_second']:,.0f}" if full else "Not measured")
    if bench.get("duplicates"):
        d = bench["duplicates"]
        st.caption(f"Resubmitting {d['resubmitted']:,} calls: {d['detected_duplicates']:,} duplicates detected, "
                   f"{d['new_records']} new records, {d['seconds']} s.")
    for title, key in (("Audit engine only", "engine"), ("Ingest + audit + SQLite", "pipeline"),
                       ("Worker processes", "workers"), ("Persistence overhead", "persistence")):
        st.markdown(f"**{title}**")
        st.dataframe([{k: v for k, v in row.items() if k != "decisions"} for row in bench[key]],
                     width="stretch", hide_index=True)


def page_about():
    st.title("Architecture and limitations")
    st.graphviz_chart('''digraph {
      rankdir=LR; node [shape=box, style=rounded, fontname=Helvetica]
      input [label="JSON / JSONL"]; ingest [label="validate"]; norm [label="normalise"]
      rules [label="rules"]; model [label="contextual model"]; fsm [label="temporal verifier"]
      decide [label="decision engine"]; redact [label="redact"]; db [label="SQLite (WAL)"]
      input -> ingest -> norm; norm -> rules; norm -> model; rules -> fsm
      rules -> decide; model -> decide; fsm -> decide; decide -> redact -> db
      db -> "dashboard"; db -> "API"; db -> "CLI"
    }''', width="stretch")
    st.subheader("Codebase graph")
    report, page = ROOT / "graphify-out" / "GRAPH_REPORT.md", ROOT / "graphify-out" / "graph.html"
    if report.is_file() and page.is_file():
        st.caption("Generated by Graphify (offline, code-only). Download the interactive graph and open it in a browser.")
        st.download_button("Download interactive graph (graph.html)", page.read_bytes(), "voiceguard_graph.html",
                           "text/html")
        with st.expander("Graphify report"):
            st.markdown(report.read_text(encoding="utf-8"))
    else:
        st.info("The Graphify output is not present in this installation.")
    modules = ROOT / "docs" / "codegraph.md"
    if modules.is_file():
        with st.expander("Module import graph (standard-library AST view, not Graphify)"):
            edges = re.findall(r"^\s+(\w+) --> (\w+)$", modules.read_text(encoding="utf-8"), re.MULTILINE)
            st.graphviz_chart("digraph { rankdir=LR; node [shape=box]; "
                              + " ".join(f'"{a}" -> "{b}";' for a, b in edges) + " }", width="stretch")
    st.markdown("""
**Limitations**
- English text transcripts only; no audio, speech-to-text errors or code-mixed speech.
- Rules and a very small model miss many paraphrases. PASS is not proof of safety.
- Trusted events are only as trustworthy as the system that sends them.
- The audit hash chain is tamper-evident against naive edits only.

**Reproduce:** `python -m voiceguard demo` · `pytest` · `python -m voiceguard evaluate` · `python -m voiceguard bench`
""")


PAGES = {"Overview": page_overview, "Audit playground": page_playground, "Audit explorer": page_explorer,
         "Policies & invariants": page_policies, "Benchmarks": page_benchmarks, "Architecture": page_about}
st.sidebar.title("🛡️ VoiceGuard")
st.sidebar.caption("Voice agent safety auditing" + (" · demo mode" if DEMO_MODE else ""))
PAGES[st.sidebar.radio("Page", list(PAGES), label_visibility="collapsed")]()
