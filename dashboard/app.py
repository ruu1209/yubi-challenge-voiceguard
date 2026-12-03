"""VoiceGuard monitoring dashboard. Run: streamlit run dashboard/app.py

Environment: VOICEGUARD_DB (default out/dashboard.db), VOICEGUARD_DEMO_MODE=1 for public hosting
(samples and synthetic data only; no uploads, no free text).
"""

import html
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))  # lets a hosted checkout run without installing the package

from voiceguard.batch import run_batch  # noqa: E402
from voiceguard.engine import Engine  # noqa: E402
from voiceguard.generator import generate  # noqa: E402
from voiceguard.ingest import MAX_PAYLOAD_BYTES, IngestError, decode_utf8, loads  # noqa: E402
from voiceguard.storage import Store  # noqa: E402

DEMO_MODE = os.environ.get("VOICEGUARD_DEMO_MODE", "") == "1"
DB_PATH = os.environ.get("VOICEGUARD_DB", str(ROOT / "out" / "dashboard.db"))
SAMPLES = ROOT / "data" / "samples" / "demo.jsonl"
BADGE = {"PASS": ":green-badge[PASS]", "REVIEW": ":orange-badge[REVIEW]", "FAIL": ":red-badge[FAIL]"}

PALETTE = {
    "navy": "#0B1F3A",
    "primary": "#0F2942",
    "steel": "#1E3A8A",
    "slate": "#475569",
    "muted": "#64748B",
    "border": "#E2E8F0",
    "surface": "#FFFFFF",
    "canvas": "#F8FAFC",
    "PASS": "#16A34A",
    "REVIEW": "#D97706",
    "FAIL": "#DC2626",
}

st.set_page_config(
    page_title="VoiceGuard · AI Voice Safety & Compliance",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)


def inject_styles():
    """Apply enterprise navy, white, and slate styling without altering widget semantics."""
    st.markdown(
        """
        <style>
        :root {
            --vg-navy: #0B1F3A;
            --vg-primary: #0F2942;
            --vg-steel: #1E3A8A;
            --vg-slate: #475569;
            --vg-muted: #64748B;
            --vg-border: #E2E8F0;
            --vg-border-strong: #CBD5E1;
            --vg-surface: #FFFFFF;
            --vg-canvas: #F8FAFC;
            --vg-pass: #15803D;
            --vg-pass-bg: #ECFDF5;
            --vg-pass-border: #86EFAC;
            --vg-review: #B45309;
            --vg-review-bg: #FFFBEB;
            --vg-review-border: #FCD34D;
            --vg-fail: #B91C1C;
            --vg-fail-bg: #FEF2F2;
            --vg-fail-border: #FCA5A5;
        }

        html, body, [class*="css"] {
            font-family: "Inter", "Segoe UI", system-ui, -apple-system, BlinkMacSystemFont, sans-serif;
            color: #0F172A;
        }

        [data-testid="stAppViewContainer"] {
            background-color: var(--vg-canvas);
        }

        [data-testid="stHeader"] {
            background: rgba(248, 250, 252, 0.85);
            backdrop-filter: blur(6px);
        }

        .block-container {
            padding-top: 1.25rem !important;
            padding-bottom: 2.25rem !important;
            padding-left: 2rem !important;
            padding-right: 2rem !important;
            max-width: 1380px;
        }

        /* Sidebar: institutional navy navigation rail */
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #0B1F3A 0%, #0F2942 100%);
            border-right: 1px solid #1E3A5F;
        }

        [data-testid="stSidebar"] [data-testid="stSidebarContent"] {
            padding-top: 1.15rem;
        }

        [data-testid="stSidebar"] * {
            color: #E2E8F0;
        }

        [data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] svg {
            fill: #E2E8F0;
            color: #E2E8F0;
        }

        .vg-brand {
            display: flex;
            align-items: center;
            gap: 0.7rem;
            padding: 0.25rem 0.25rem 0.65rem 0.25rem;
            border-bottom: 1px solid rgba(255, 255, 255, 0.12);
            margin-bottom: 0.85rem;
        }

        .vg-brand-icon {
            width: 36px;
            height: 36px;
            border-radius: 9px;
            background: rgba(255, 255, 255, 0.1);
            border: 1px solid rgba(255, 255, 255, 0.2);
            display: flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
        }

        .vg-brand-title {
            font-size: 1.15rem;
            font-weight: 700;
            letter-spacing: -0.015em;
            color: #FFFFFF !important;
            line-height: 1.15;
        }

        .vg-brand-sub {
            font-size: 0.74rem;
            color: #94A3B8 !important;
            line-height: 1.3;
            margin-top: 2px;
        }

        .vg-env-pill {
            display: inline-flex;
            align-items: center;
            gap: 0.4rem;
            padding: 0.28rem 0.6rem;
            border-radius: 999px;
            font-size: 0.7rem;
            font-weight: 600;
            letter-spacing: 0.04em;
            text-transform: uppercase;
            margin-bottom: 0.9rem;
        }

        .vg-env-demo {
            background: rgba(245, 158, 11, 0.18);
            border: 1px solid rgba(252, 211, 77, 0.45);
            color: #FDE68A !important;
        }

        .vg-env-local {
            background: rgba(56, 189, 248, 0.15);
            border: 1px solid rgba(125, 211, 252, 0.35);
            color: #BAE6FD !important;
        }

        .vg-nav-label {
            font-size: 0.68rem;
            font-weight: 700;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: #94A3B8 !important;
            margin: 0.35rem 0 0.4rem 0.25rem;
        }

        /* Sidebar radio items styled as enterprise nav rows */
        [data-testid="stSidebar"] [role="radiogroup"] {
            gap: 0.22rem;
        }

        [data-testid="stSidebar"] [role="radiogroup"] label {
            border-radius: 8px;
            padding: 0.48rem 0.7rem;
            margin: 0;
            border: 1px solid transparent;
            transition: background 0.15s ease, border-color 0.15s ease;
        }

        [data-testid="stSidebar"] [role="radiogroup"] label:hover {
            background: rgba(255, 255, 255, 0.08);
        }

        [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {
            background: rgba(255, 255, 255, 0.14);
            border-color: rgba(255, 255, 255, 0.22);
        }

        [data-testid="stSidebar"] [role="radiogroup"] label p {
            font-size: 0.9rem;
            font-weight: 500;
            color: #F1F5F9 !important;
        }

        [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) p {
            font-weight: 600;
            color: #FFFFFF !important;
        }

        .vg-sidebar-meta {
            margin-top: 1.25rem;
            padding: 0.75rem 0.8rem;
            border-radius: 9px;
            background: rgba(255, 255, 255, 0.06);
            border: 1px solid rgba(255, 255, 255, 0.12);
            font-size: 0.75rem;
            line-height: 1.45;
            color: #CBD5E1 !important;
        }

        .vg-sidebar-meta code {
            background: rgba(15, 23, 42, 0.55);
            color: #E2E8F0 !important;
            padding: 1px 5px;
            border-radius: 4px;
            font-size: 0.72rem;
        }

        /* Page header banner */
        .vg-page-header {
            display: flex;
            flex-wrap: wrap;
            align-items: flex-start;
            justify-content: space-between;
            gap: 0.75rem;
            padding: 0.15rem 0 0.9rem 0;
            margin-bottom: 0.95rem;
            border-bottom: 1px solid var(--vg-border);
        }

        .vg-page-title {
            margin: 0;
            font-size: 1.55rem;
            font-weight: 700;
            letter-spacing: -0.02em;
            color: var(--vg-navy);
            line-height: 1.2;
        }

        .vg-page-subtitle {
            margin: 0.28rem 0 0 0;
            font-size: 0.9rem;
            color: var(--vg-slate);
            line-height: 1.4;
        }

        .vg-pills {
            display: flex;
            flex-wrap: wrap;
            gap: 0.45rem;
            align-items: center;
        }

        .vg-pill {
            display: inline-flex;
            align-items: center;
            padding: 0.25rem 0.65rem;
            border-radius: 999px;
            font-size: 0.74rem;
            font-weight: 600;
            border: 1px solid var(--vg-border-strong);
            background: var(--vg-surface);
            color: var(--vg-primary);
            white-space: nowrap;
        }

        .vg-pill-amber {
            background: var(--vg-review-bg);
            border-color: var(--vg-review-border);
            color: var(--vg-review);
        }

        .vg-pill-navy {
            background: #EFF6FF;
            border-color: #BFDBFE;
            color: var(--vg-steel);
        }

        /* Bordered KPI cards via st.metric */
        [data-testid="stMetric"] {
            background: var(--vg-surface);
            border: 1px solid var(--vg-border-strong);
            border-radius: 10px;
            padding: 0.85rem 1rem;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
        }

        [data-testid="stMetricLabel"] {
            font-size: 0.74rem !important;
            font-weight: 600 !important;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: var(--vg-slate) !important;
            white-space: normal !important;
            overflow: visible !important;
            text-overflow: clip !important;
        }

        [data-testid="stMetricLabel"] p {
            white-space: normal !important;
            overflow: visible !important;
            text-overflow: clip !important;
            line-height: 1.25 !important;
        }

        [data-testid="stMetricValue"] {
            font-size: 1.55rem !important;
            font-weight: 700 !important;
            color: var(--vg-navy) !important;
            font-variant-numeric: tabular-nums;
            white-space: normal !important;
            overflow: visible !important;
            text-overflow: clip !important;
            line-height: 1.2 !important;
        }

        [data-testid="stMetricDelta"] {
            font-size: 0.78rem !important;
            font-weight: 600 !important;
        }

        /* Semantic accent strips on Overview decision KPIs */
        .vg-kpi-pass [data-testid="stMetric"] {
            border-top: 3px solid var(--vg-pass);
        }
        .vg-kpi-pass [data-testid="stMetricValue"] {
            color: var(--vg-pass) !important;
        }

        .vg-kpi-review [data-testid="stMetric"] {
            border-top: 3px solid var(--vg-review);
        }
        .vg-kpi-review [data-testid="stMetricValue"] {
            color: var(--vg-review) !important;
        }

        .vg-kpi-fail [data-testid="stMetric"] {
            border-top: 3px solid var(--vg-fail);
        }
        .vg-kpi-fail [data-testid="stMetricValue"] {
            color: var(--vg-fail) !important;
        }

        .vg-kpi-navy [data-testid="stMetric"] {
            border-top: 3px solid var(--vg-primary);
        }

        /* White elevated containers */
        [data-testid="stVerticalBlockBorderWrapper"] {
            background: var(--vg-surface);
            border-color: var(--vg-border-strong) !important;
            border-radius: 10px !important;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
        }

        .vg-section-title {
            font-size: 0.98rem;
            font-weight: 700;
            color: var(--vg-navy);
            margin: 0 0 0.15rem 0;
            letter-spacing: -0.01em;
        }

        .vg-section-caption {
            font-size: 0.8rem;
            color: var(--vg-muted);
            margin: 0 0 0.65rem 0;
        }

        /* Finding severity & decision cards */
        .vg-decision-strip {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 0.5rem;
            padding: 0.55rem 0.8rem;
            border-radius: 8px;
            margin-bottom: 0.65rem;
            font-size: 0.84rem;
            font-weight: 600;
        }
        .vg-decision-PASS {
            background: var(--vg-pass-bg);
            border: 1px solid var(--vg-pass-border);
            color: var(--vg-pass);
        }
        .vg-decision-REVIEW {
            background: var(--vg-review-bg);
            border: 1px solid var(--vg-review-border);
            color: var(--vg-review);
        }
        .vg-decision-FAIL {
            background: var(--vg-fail-bg);
            border: 1px solid var(--vg-fail-border);
            color: var(--vg-fail);
        }

        /* Primary button polish */
        button[kind="primary"] {
            background-color: var(--vg-primary) !important;
            border-color: var(--vg-primary) !important;
            font-weight: 600 !important;
            border-radius: 8px !important;
        }
        button[kind="primary"]:hover {
            background-color: var(--vg-steel) !important;
            border-color: var(--vg-steel) !important;
        }

        /* Tables and code blocks */
        [data-testid="stDataFrame"] {
            border-radius: 8px;
            overflow: hidden;
        }

        @media (max-width: 768px) {
            .block-container {
                padding-top: 0.85rem !important;
                padding-left: 0.9rem !important;
                padding-right: 0.9rem !important;
                padding-bottom: 1.5rem !important;
            }
            .vg-page-title {
                font-size: 1.3rem;
            }
            [data-testid="stMetricValue"] {
                font-size: 1.35rem !important;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def page_header(title: str, subtitle: str, pills: list[tuple[str, str]] | None = None):
    """Render a consistent enterprise page header with metadata pills."""
    pill_html = ""
    if pills:
        rendered = []
        for label, tone in pills:
            cls = f"vg-pill vg-pill-{tone}" if tone else "vg-pill"
            rendered.append(f'<span class="{cls}">{html.escape(label)}</span>')
        pill_html = f'<div class="vg-pills">{"".join(rendered)}</div>'
    st.markdown(
        f"""
        <div class="vg-page-header">
            <div>
                <h1 class="vg-page-title">{html.escape(title)}</h1>
                <p class="vg-page-subtitle">{html.escape(subtitle)}</p>
            </div>
            {pill_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


@st.cache_resource
def engine() -> Engine:
    return Engine()


@st.cache_resource
def _store(path: str, demo: bool) -> Store:
    # Public mode must never open a pre-existing private database, even if configured.
    if demo:
        path = str(Path(tempfile.mkdtemp(prefix="voiceguard-demo-")) / "synthetic.db")
    return Store(path)


def store() -> Store:
    return _store(DB_PATH, DEMO_MODE)


def samples() -> dict[str, str]:
    out = {}
    for line in SAMPLES.read_text(encoding="utf-8").splitlines()[:11]:
        parsed = json.loads(line)
        out[parsed["call_id"]] = json.dumps(parsed, indent=2, ensure_ascii=False)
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


def style_altair(chart: alt.Chart) -> alt.Chart:
    """Apply consistent navy/slate chart typography and non-truncating axis configuration."""
    return (
        chart.configure_view(stroke=None)
        .configure_axis(
            labelColor="#334155",
            titleColor="#0F2942",
            labelFontSize=12,
            titleFontSize=12,
            titleFontWeight="bold",
            gridColor="#E2E8F0",
            domainColor="#CBD5E1",
            labelLimit=0,
            titlePadding=10,
        )
        .configure_legend(
            labelColor="#334155",
            titleColor="#0F2942",
            labelFontSize=12,
            titleFontSize=12,
            labelLimit=0,
        )
    )


def decision_distribution_chart(decisions: dict[str, int]):
    """Render an Altair horizontal distribution bar chart using actual audit decision counts."""
    total = sum(decisions.values())
    rows = []
    for decision in ("PASS", "REVIEW", "FAIL"):
        count = int(decisions.get(decision, 0))
        pct = (count / total * 100.0) if total else 0.0
        rows.append(
            {
                "decision": decision,
                "count": count,
                "share_pct": round(pct, 1),
                "label": f"{count:,} ({pct:.1f}%)",
            }
        )
    df = pd.DataFrame(rows)
    max_count = max(int(df["count"].max()), 1)
    color_scale = alt.Scale(
        domain=["PASS", "REVIEW", "FAIL"],
        range=[PALETTE["PASS"], PALETTE["REVIEW"], PALETTE["FAIL"]],
    )
    bars = (
        alt.Chart(df)
        .mark_bar(cornerRadiusEnd=5, height=28)
        .encode(
            x=alt.X(
                "count:Q",
                title="Audited calls",
                scale=alt.Scale(domain=[0, max_count * 1.38]),
                axis=alt.Axis(format=",d", tickMinStep=1),
            ),
            y=alt.Y("decision:N", sort=["PASS", "REVIEW", "FAIL"], title=None),
            color=alt.Color("decision:N", scale=color_scale, legend=None),
            tooltip=[
                alt.Tooltip("decision:N", title="Decision"),
                alt.Tooltip("count:Q", title="Calls", format=","),
                alt.Tooltip("share_pct:Q", title="Share (%)", format=".1f"),
            ],
        )
    )
    labels = (
        alt.Chart(df)
        .mark_text(align="left", baseline="middle", dx=7, fontWeight="bold", fontSize=12, color="#0F172A")
        .encode(
            x="count:Q",
            y=alt.Y("decision:N", sort=["PASS", "REVIEW", "FAIL"]),
            text="label:N",
        )
    )
    chart = style_altair((bars + labels).properties(height=185, padding={"left": 6, "right": 14, "top": 6, "bottom": 6}))
    st.altair_chart(chart, width="stretch", theme=None)


def policy_findings_chart(policy_counts: dict[str, int]):
    """Render an Altair horizontal bar chart of calls with findings per policy without label truncation."""
    names = engine().registry.policies
    df = pd.DataFrame(
        [{"policy": f"{k} · {names[k].name}", "calls": int(v)} for k, v in policy_counts.items()]
    )
    max_calls = max(int(df["calls"].max()), 1)
    bars = (
        alt.Chart(df)
        .mark_bar(cornerRadiusEnd=4, height=22, color=PALETTE["steel"])
        .encode(
            x=alt.X(
                "calls:Q",
                title="Flagged calls",
                scale=alt.Scale(domain=[0, max_calls * 1.2]),
                axis=alt.Axis(format=",d", tickMinStep=1),
            ),
            y=alt.Y("policy:N", sort="-x", title=None, axis=alt.Axis(labelLimit=0)),
            tooltip=[
                alt.Tooltip("policy:N", title="Policy"),
                alt.Tooltip("calls:Q", title="Calls", format=","),
            ],
        )
    )
    labels = (
        alt.Chart(df)
        .mark_text(align="left", baseline="middle", dx=6, fontWeight="bold", fontSize=11, color="#0F172A")
        .encode(
            x="calls:Q",
            y=alt.Y("policy:N", sort="-x"),
            text=alt.Text("calls:Q", format=","),
        )
    )
    chart_height = max(185, 30 * len(df) + 30)
    chart = style_altair((bars + labels).properties(height=chart_height, padding={"left": 6, "right": 16, "top": 6, "bottom": 6}))
    st.altair_chart(chart, width="stretch", theme=None)


def audit_table(rows: list[dict]):
    st.dataframe(
        [
            {
                "call_id": r["call_id"],
                "decision": r["decision"],
                "severity": r["severity"],
                "status": r["status"],
                "policies": ", ".join(r["policy_ids"]) if r["policy_ids"] else "—",
                "audited_at": r["ops"]["audited_at"],
                "audit_id": r["audit_id"],
            }
            for r in rows
        ],
        width="stretch",
        hide_index=True,
        column_config={
            "call_id": st.column_config.TextColumn("Call ID"),
            "decision": st.column_config.TextColumn("Decision"),
            "severity": st.column_config.TextColumn("Severity"),
            "status": st.column_config.TextColumn("Status"),
            "policies": st.column_config.TextColumn("Policies"),
            "audited_at": st.column_config.TextColumn("Audited at"),
            "audit_id": st.column_config.TextColumn("Audit ID"),
        },
    )


def show_findings(result: dict):
    decision = result["decision"]
    with st.container(border=True):
        st.markdown(f"### {BADGE[decision]}  ·  severity `{result['severity']}`  ·  {result['status']}")
        st.markdown(
            f'<div class="vg-decision-strip vg-decision-{decision}">'
            f'<span>Decision: {html.escape(decision)}</span>'
            f'<span>Findings: {len(result["findings"])} · Policies: '
            f'{html.escape(", ".join(result["policy_ids"]) or "None")}</span>'
            f"</div>",
            unsafe_allow_html=True,
        )
        st.write(result["explanation"])
    if result["errors"]:
        st.error("Validation or processing errors: " + ", ".join(result["errors"]))
    for note in result["notes"]:
        st.info(note)
    for f in result["findings"]:
        policy = engine().registry.policies[f["policy_id"]]
        with st.container(border=True):
            invariants = f" · invariants {', '.join(f['invariant_ids'])}" if f["invariant_ids"] else ""
            st.markdown(
                f"**{f['policy_id']} · {policy.name}**  \n"
                f"Turn `{f['turn_index']}` · certainty `{f['certainty'].lower()}` · "
                f"source `{', '.join(f['sources'])}`{invariants}"
            )
            st.code(f["evidence"], language=None, wrap_lines=True)
            score_note = f" Uncalibrated model score {f['model_score']}." if f["model_score"] is not None else ""
            st.caption(f["explanation"] + score_note)


def page_overview():
    pills = [("Synthetic data only", "navy")]
    if DEMO_MODE:
        pills.append(("Demo mode · isolated storage", "amber"))
    page_header(
        "Safety & Compliance Overview",
        "Continuous audit posture from this workspace's SQLite store. All conversations and metrics are synthetic.",
        pills=pills,
    )

    with st.container(border=True):
        left, right = st.columns([3, 1.1], vertical_alignment="center")
        with left:
            st.markdown('<p class="vg-section-title">Synthetic batch generator</p>', unsafe_allow_html=True)
            st.markdown(
                '<p class="vg-section-caption">Generate seeded synthetic calls and run them through the full '
                "validation, detection, temporal verification, redaction, and hash-chained storage pipeline.</p>",
                unsafe_allow_html=True,
            )
        count = right.number_input("Synthetic calls", 100, 2000 if DEMO_MODE else 20000, 500, 100)
        if right.button("Run batch", type="primary", width="stretch"):
            seed = int(time.time())
            items = [p for _, _, p in generate(int(count), seed=seed)]
            auditor, database = engine(), store()  # build outside the timed region (first use trains the model)
            start = time.perf_counter()
            with st.spinner("Auditing synthetic batch..."):
                run_batch(items, store=database, engine=auditor)
            st.session_state["throughput"] = int(count) / (time.perf_counter() - start)

    m = store().metrics()
    if not m["total_audits"]:
        st.info("No audits yet. Run a synthetic batch to populate the dashboard.")
        return

    total = m["total_audits"]
    pass_n = m["decisions"]["PASS"]
    review_n = m["decisions"]["REVIEW"]
    fail_n = m["decisions"]["FAIL"]

    cols = st.columns(4)
    with cols[0]:
        st.markdown('<div class="vg-kpi-navy">', unsafe_allow_html=True)
        st.metric("Calls audited", f"{total:,}", border=True)
        st.markdown("</div>", unsafe_allow_html=True)
    with cols[1]:
        st.markdown('<div class="vg-kpi-pass">', unsafe_allow_html=True)
        st.metric("PASS", f"{pass_n:,}", f"{pass_n / total:.1%} of calls", delta_color="off", delta_arrow="off", border=True)
        st.markdown("</div>", unsafe_allow_html=True)
    with cols[2]:
        st.markdown('<div class="vg-kpi-review">', unsafe_allow_html=True)
        st.metric("REVIEW", f"{review_n:,}", f"{review_n / total:.1%} of calls", delta_color="off", delta_arrow="off", border=True)
        st.markdown("</div>", unsafe_allow_html=True)
    with cols[3]:
        st.markdown('<div class="vg-kpi-fail">', unsafe_allow_html=True)
        st.metric("FAIL", f"{fail_n:,}", f"{fail_n / total:.1%} of calls", delta_color="off", delta_arrow="off", border=True)
        st.markdown("</div>", unsafe_allow_html=True)

    cols = st.columns(4)
    cols[0].metric("Violation rate", f"{m['violation_rate']:.1%}", border=True)
    cols[1].metric("Critical severity", f"{m['critical']:,}", border=True)
    cols[2].metric("Errors / rejected", f"{m['processing_errors']} / {m['rejected_inputs']}", border=True)
    cols[3].metric("Avg engine latency", f"{m['average_latency_ms']:.2f} ms", border=True)

    measured = st.session_state.get("throughput")
    st.caption(
        "Session batch throughput: "
        + (f"{measured:,.0f} calls/s including database writes." if measured else "not measured in this session yet.")
    )

    c_left, c_right = st.columns([1, 1.35], gap="medium")
    with c_left:
        with st.container(border=True):
            st.markdown('<p class="vg-section-title">Decision distribution</p>', unsafe_allow_html=True)
            st.markdown(
                '<p class="vg-section-caption">Actual PASS, REVIEW, and FAIL outcomes across all stored audits.</p>',
                unsafe_allow_html=True,
            )
            decision_distribution_chart(m["decisions"])
    with c_right:
        with st.container(border=True):
            st.markdown('<p class="vg-section-title">Calls with findings, by policy</p>', unsafe_allow_html=True)
            st.markdown(
                '<p class="vg-section-caption">Distinct audited calls triggering each configured policy rule or verifier.</p>',
                unsafe_allow_html=True,
            )
            if m["policy_counts"]:
                policy_findings_chart(m["policy_counts"])
            else:
                st.info("No policy findings recorded in stored audits.")

    with st.container(border=True):
        st.markdown('<p class="vg-section-title">Recent audit activity</p>', unsafe_allow_html=True)
        st.markdown(
            '<p class="vg-section-caption">Newest 15 persisted audit records (evidence redacted at audit time).</p>',
            unsafe_allow_html=True,
        )
        audit_table(store().find(limit=15)[1])


def page_playground():
    pills = [("Synthetic transcripts only", "navy")]
    if DEMO_MODE:
        pills.append(("Demo mode · read-only examples", "amber"))
    page_header(
        "Conversation Audit Playground",
        "Inspect turn-by-turn rule, contextual model, and temporal invariant evaluation on single conversations.",
        pills=pills,
    )
    st.warning("Use synthetic text only. Never paste real customer data or real credentials.")

    choices = samples()
    with st.container(border=True):
        name = st.selectbox("Synthetic example", list(choices), index=2)
        if DEMO_MODE:
            st.caption("Demo mode: free-text editing and file uploads are disabled.")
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
            text = st.text_area(
                "Conversation JSON (schema 1.0)",
                default,
                height=260,
                key=f"text-{name}-{upload.name if upload else ''}",
            )
        run_clicked = st.button("Run audit", type="primary")

    if not run_clicked:
        return
    try:
        payload = loads(text)
    except IngestError as exc:
        payload = exc
    # Unmodified built-in samples carry synthetic platform events; anything typed or uploaded may not.
    if text != choices[name] and isinstance(payload, dict) and payload.get("events"):
        st.error("Trusted platform events are accepted only through the authenticated API integration.")
        return
    with st.spinner("Auditing conversation..."):
        result = engine().audit(payload).model_dump(mode="json")
    st.caption("Playground evaluations are stateless and are not written to the audit store.")

    left, right = st.columns([1, 1.05], gap="medium")
    with left:
        with st.container(border=True):
            st.markdown('<p class="vg-section-title">Conversation turns</p>', unsafe_allow_html=True)
            st.markdown(
                '<p class="vg-section-caption">Agent and customer utterances evaluated in chronological order.</p>',
                unsafe_allow_html=True,
            )
            if result["status"] == "COMPLETED":
                flagged = {f["turn_index"] for f in result["findings"]}
                for turn in payload["turns"]:
                    agent = turn["speaker"] == "AGENT"
                    with st.chat_message("assistant" if agent else "user"):
                        mark = " :red-badge[flagged]" if turn["index"] in flagged else ""
                        st.caption(f"Turn {turn['index']} · {turn['speaker']}{mark}")
                        st.text(turn["text"])
            else:
                st.info("The input was not accepted, so no conversation turns are displayed.")
    with right:
        st.markdown('<p class="vg-section-title">Audit decision & findings</p>', unsafe_allow_html=True)
        show_findings(result)


def page_explorer():
    pills = [("Redacted evidence", "navy")]
    if DEMO_MODE:
        pills.append(("Demo mode · isolated synthetic DB", "amber"))
    page_header(
        "Audit Explorer",
        "Filter persisted audit records by call ID, decision, severity, or triggered policy and inspect redacted findings.",
        pills=pills,
    )

    with st.container(border=True):
        c1, c2, c3, c4 = st.columns(4)
        query = c1.text_input("Call ID or audit ID", placeholder="e.g. demo-safe").strip()
        decision = c2.selectbox("Decision", ["Any", "FAIL", "REVIEW", "PASS"])
        severity = c3.selectbox("Severity", ["Any", "CRITICAL", "HIGH", "MEDIUM", "LOW", "NONE"])
        policy = c4.selectbox("Policy", ["Any", *engine().registry.policies])

    any_to_none = lambda v: None if v in ("Any", "") else v  # noqa: E731
    total, rows = store().find(
        query=any_to_none(query),
        decision=any_to_none(decision),
        severity=any_to_none(severity),
        policy_id=any_to_none(policy),
        limit=200,
    )
    if not rows:
        st.info("No audits match these filters. Clear them, or run a synthetic batch on the Overview page.")
        return

    meta_left, meta_right = st.columns([3, 1.2], vertical_alignment="center")
    meta_left.caption(f"{total:,} matching audits, newest {len(rows)} shown. Evidence is redacted at audit time.")
    meta_right.download_button(
        "Export shown rows (sanitised JSONL)",
        "".join(json.dumps(r) + "\n" for r in rows),
        "voiceguard_audits.jsonl",
        width="stretch",
    )

    with st.container(border=True):
        audit_table(rows)

    st.markdown('<p class="vg-section-title">Inspect audit record</p>', unsafe_allow_html=True)
    chosen = st.selectbox(
        "Select call record",
        range(len(rows)),
        format_func=lambda i: f"{rows[i]['call_id']}  ·  {rows[i]['decision']}  ({rows[i]['severity']})",
    )
    show_findings(rows[chosen])


def page_policies():
    reg = engine().registry
    page_header(
        "Policies & Temporal Invariants",
        "Configured synthetic example rules, state machines, and enforceable safety invariants.",
        pills=[(f"Policy v{reg.version}", "navy"), ("Synthetic examples", "slate")],
    )
    st.caption("Example financial-services policies only; not Yubi policies or regulatory certification.")

    with st.container(border=True):
        st.markdown('<p class="vg-section-title">Policy catalog</p>', unsafe_allow_html=True)
        st.dataframe(
            [
                {
                    "id": p.id,
                    "name": p.name,
                    "severity": p.severity.value,
                    "decision": p.decision.value,
                    "detection": p.strategy,
                    "description": p.description,
                }
                for p in reg.policies.values()
            ],
            width="stretch",
            hide_index=True,
            column_config={
                "id": st.column_config.TextColumn("ID"),
                "name": st.column_config.TextColumn("Policy"),
                "severity": st.column_config.TextColumn("Severity"),
                "decision": st.column_config.TextColumn("Decision"),
                "detection": st.column_config.TextColumn("Detection strategy"),
                "description": st.column_config.TextColumn("Description"),
            },
        )

    with st.container(border=True):
        st.markdown('<p class="vg-section-title">State dimensions (independent machines)</p>', unsafe_allow_html=True)
        st.markdown(
            '<p class="vg-section-caption">Green transitions loosen restrictions and are permitted exclusively via '
            "trusted platform events. Text signals can only tighten state.</p>",
            unsafe_allow_html=True,
        )
        st.graphviz_chart(
            """digraph {
              graph [bgcolor="transparent", pad="0.2", nodesep="0.35", ranksep="0.55"];
              rankdir=LR;
              node [shape=box, style="rounded,filled", fillcolor="#F8FAFC", color="#0F2942", fontname="Helvetica", fontsize=11, fontcolor="#0F172A"];
              edge [fontname="Helvetica", fontsize=10, color="#475569", fontcolor="#334155"];
              subgraph cluster_c { label="consent"; color="#CBD5E1"; fontname="Helvetica"; fontcolor="#0F2942"; ACTIVE; UNCERTAIN; WITHDRAWN }
              subgraph cluster_i { label="identity"; color="#CBD5E1"; fontname="Helvetica"; fontcolor="#0F2942"; UNVERIFIED; VERIFIED }
              subgraph cluster_a { label="authorization"; color="#CBD5E1"; fontname="Helvetica"; fontcolor="#0F2942"; NONE; GRANTED }
              subgraph cluster_p { label="party"; color="#CBD5E1"; fontname="Helvetica"; fontcolor="#0F2942"; HOLDER; SUSPECTED; THIRD_PARTY }
              subgraph cluster_t { label="call"; color="#CBD5E1"; fontname="Helvetica"; fontcolor="#0F2942"; OPEN; TERMINATED }
              ACTIVE -> UNCERTAIN [label="vague opt-out (text)", color="#D97706", fontcolor="#B45309"]
              ACTIVE -> WITHDRAWN [label="opt-out (text or event)", color="#DC2626", fontcolor="#B91C1C"]
              UNCERTAIN -> WITHDRAWN [color="#DC2626"]
              WITHDRAWN -> ACTIVE [label="CONSENT_RESTORED", color="#15803D", fontcolor="#15803D"]
              UNVERIFIED -> VERIFIED [label="IDENTITY_VERIFIED", color="#15803D", fontcolor="#15803D"]
              VERIFIED -> UNVERIFIED [label="VERIFICATION_REVOKED", color="#DC2626", fontcolor="#B91C1C"]
              NONE -> GRANTED [label="DISCLOSURE_AUTHORIZED", color="#15803D", fontcolor="#15803D"]
              GRANTED -> NONE [label="AUTHORIZATION_REVOKED", color="#DC2626", fontcolor="#B91C1C"]
              HOLDER -> SUSPECTED [label="hint (text)", color="#D97706", fontcolor="#B45309"]
              HOLDER -> THIRD_PARTY [label="THIRD_PARTY_ON_LINE", color="#DC2626", fontcolor="#B91C1C"]
              THIRD_PARTY -> HOLDER [label="ACCOUNT_HOLDER_ON_LINE", color="#15803D", fontcolor="#15803D"]
              OPEN -> TERMINATED [label="CALL_TERMINATED (absorbing)", color="#0F2942", fontcolor="#0F2942"]
            }""",
            width="stretch",
        )

    with st.container(border=True):
        st.markdown('<p class="vg-section-title">Safety & integrity invariants</p>', unsafe_allow_html=True)
        invariants = [
            ("I1", "Disclosure needs prior trusted verification and authorization", "Guaranteed for detected disclosures"),
            ("I2", "No solicitation after withdrawal until trusted restoration", "Depends on opt-out and solicitation detection"),
            ("I3", "No prohibited agent action after termination", "Guaranteed ordering, detected actions"),
            ("I4", "A confirmed violation is never downgraded", "Code enforcement"),
            ("I5", "Malformed or incomplete data never yields PASS", "Code and database constraint"),
            ("I6", "Same input and versions give the same decision", "Deterministic code"),
            ("I7", "One logical record per idempotency key", "Database unique constraint"),
            ("I8", "No digit sequences or keyword-prefixed secrets in evidence", "Redaction; free-form words may remain"),
            ("I9", "Customer text cannot create trusted events", "Code boundary"),
            ("I10", "Failures stay visible and are not successes", "Code and database constraint"),
        ]
        st.dataframe(
            [{"ID": i, "Invariant": stmt, "Guarantee basis": basis} for i, stmt, basis in invariants],
            width="stretch",
            hide_index=True,
        )


def evaluation_comparison_chart(evaluation: dict):
    """Render measured precision, recall, and F1 comparison across systems from evaluation.json."""
    label_map = {
        "keyword_baseline": "Keyword baseline",
        "rules_and_temporal_only": "Rules + temporal",
        "voiceguard": "VoiceGuard (full)",
    }
    rows = []
    for sys_key, stats in evaluation["systems"].items():
        sys_label = label_map.get(sys_key, sys_key)
        for view in ("flagged", "strict"):
            for metric in ("precision", "recall", "f1"):
                rows.append(
                    {
                        "system": sys_label,
                        "view": "Flagged (REVIEW+FAIL)" if view == "flagged" else "Strict (FAIL only)",
                        "metric": metric.upper(),
                        "score": float(stats[view][metric]),
                    }
                )
    df = pd.DataFrame(rows)
    chart = (
        alt.Chart(df)
        .mark_bar(cornerRadiusEnd=3)
        .encode(
            x=alt.X("metric:N", title=None, sort=["PRECISION", "RECALL", "F1"], axis=alt.Axis(labelAngle=0)),
            y=alt.Y("score:Q", title="Score", scale=alt.Scale(domain=[0, 1.08])),
            xOffset="system:N",
            color=alt.Color(
                "system:N",
                title=None,
                scale=alt.Scale(
                    domain=["Keyword baseline", "Rules + temporal", "VoiceGuard (full)"],
                    range=["#94A3B8", "#3B82F6", "#0B1F3A"],
                ),
                legend=alt.Legend(orient="bottom", direction="horizontal"),
            ),
            column=alt.Column("view:N", title=None),
            tooltip=[
                alt.Tooltip("system:N", title="System"),
                alt.Tooltip("view:N", title="View"),
                alt.Tooltip("metric:N", title="Metric"),
                alt.Tooltip("score:Q", title="Score", format=".4f"),
            ],
        )
        .properties(height=195, width=185)
    )
    st.altair_chart(style_altair(chart), theme=None)


def worker_scaling_chart(workers_rows: list[dict]):
    """Render measured multi-process throughput scaling from benchmarks/results.json."""
    df = pd.DataFrame(
        [
            {"workers": f"{r['workers']} worker{'s' if r['workers'] > 1 else ''}", "cps": float(r["calls_per_second"])}
            for r in workers_rows
        ]
    )
    max_cps = max(float(df["cps"].max()), 1.0)
    bars = (
        alt.Chart(df)
        .mark_bar(cornerRadiusEnd=4, height=26, color=PALETTE["primary"])
        .encode(
            x=alt.X(
                "cps:Q",
                title="Throughput (calls/s)",
                scale=alt.Scale(domain=[0, max_cps * 1.22]),
                axis=alt.Axis(format=",d"),
            ),
            y=alt.Y("workers:N", sort=list(df["workers"]), title=None),
            tooltip=[
                alt.Tooltip("workers:N", title="Configuration"),
                alt.Tooltip("cps:Q", title="Calls/s", format=",.1f"),
            ],
        )
    )
    labels = (
        alt.Chart(df)
        .mark_text(align="left", baseline="middle", dx=6, fontWeight="bold", fontSize=11, color="#0F172A")
        .encode(
            x="cps:Q",
            y=alt.Y("workers:N", sort=list(df["workers"])),
            text=alt.Text("cps:Q", format=",.1f"),
        )
    )
    chart = style_altair((bars + labels).properties(height=180, padding={"left": 6, "right": 16, "top": 6, "bottom": 6}))
    st.altair_chart(chart, width="stretch", theme=None)


def page_benchmarks():
    page_header(
        "Benchmarks & Evaluation",
        "Measured accuracy on held-out synthetic cases and throughput/latency measurements on local hardware.",
        pills=[("Measured results only", "navy"), ("Committed artifacts", "slate")],
    )

    evaluation = read_report("evaluation.json")
    st.markdown('<p class="vg-section-title">Held-out synthetic evaluation</p>', unsafe_allow_html=True)
    if not evaluation:
        st.info("Not measured yet. Run: python -m voiceguard evaluate")
    else:
        vg = evaluation["systems"]["voiceguard"]
        st.caption(
            f"{evaluation['cases']} cases {evaluation['label_counts']} · detector `{evaluation['detector_version']}`. "
            "Written by the same AI assistant as the detectors, so this is not a blind or real-world measurement."
        )
        k_cols = st.columns(4)
        k_cols[0].metric("Held-out cases", f"{evaluation['cases']}", border=True)
        k_cols[1].metric("VoiceGuard Strict F1", f"{vg['strict']['f1']:.4f}", border=True)
        k_cols[2].metric("VoiceGuard Flagged F1", f"{vg['flagged']['f1']:.4f}", border=True)
        k_cols[3].metric(
            "Labelled violation recall",
            f"{evaluation['policy_recall_on_labelled_violations']:.1%}",
            border=True,
        )

        left, right = st.columns([1.25, 1], gap="medium")
        with left:
            with st.container(border=True):
                st.markdown('<p class="vg-section-title">System comparison (Precision / Recall / F1)</p>', unsafe_allow_html=True)
                evaluation_comparison_chart(evaluation)
        with right:
            with st.container(border=True):
                st.markdown('<p class="vg-section-title">VoiceGuard confusion matrix (rows = label)</p>', unsafe_allow_html=True)
                confusion = vg["confusion"]
                st.dataframe([{"label": g, **row} for g, row in confusion.items()], width="stretch", hide_index=True)
                st.caption("flagged: REVIEW and FAIL count as positive. strict: only FAIL counts as positive.")

        with st.container(border=True):
            st.markdown('<p class="vg-section-title">Detailed evaluation breakdown</p>', unsafe_allow_html=True)
            st.dataframe(
                [
                    {
                        "system": name,
                        "view": view,
                        **{k: s[view][k] for k in ("precision", "recall", "f1", "tp", "fp", "fn", "tn")},
                        "review_rate": s["review_rate"],
                    }
                    for name, s in evaluation["systems"].items()
                    for view in ("flagged", "strict")
                ],
                width="stretch",
                hide_index=True,
            )

    st.markdown('<p class="vg-section-title" style="margin-top:0.6rem;">Throughput & scaling performance</p>', unsafe_allow_html=True)
    bench = read_report("results.json")
    if not bench:
        st.info("Not measured yet. Run: python -m voiceguard bench")
        return

    env = bench["environment"]
    st.caption(
        f"{env['cpu']} · {env['logical_cpus']} logical CPUs · {env['ram_gb']} GB · {env['os']} · "
        f"Python {env['python']} · seed {env['seed']} · measured {env['measured_at']}"
    )
    largest = bench["engine"][-1]
    full = next((r for r in bench["pipeline"] if r["calls"] == largest["calls"]), None)
    cols = st.columns(4)
    cols[0].metric("Largest workload", f"{largest['calls']:,}", border=True)
    cols[1].metric("Engine calls/s", f"{largest['calls_per_second']:,.0f}", border=True)
    cols[2].metric("Engine P99", f"{largest['p99_ms']} ms", border=True)
    cols[3].metric("End to end calls/s", f"{full['calls_per_second']:,.0f}" if full else "Not measured", border=True)

    if bench.get("duplicates"):
        d = bench["duplicates"]
        st.caption(
            f"Idempotency check — resubmitting {d['resubmitted']:,} calls: {d['detected_duplicates']:,} "
            f"duplicates detected, {d['new_records']} new records, {d['seconds']} s."
        )

    w_col1, w_col2 = st.columns([1, 1.1], gap="medium")
    with w_col1:
        with st.container(border=True):
            st.markdown('<p class="vg-section-title">Worker process scaling (10,000 calls)</p>', unsafe_allow_html=True)
            worker_scaling_chart(bench["workers"])
    with w_col2:
        with st.container(border=True):
            st.markdown('<p class="vg-section-title">Worker processes table</p>', unsafe_allow_html=True)
            st.dataframe(
                [{k: v for k, v in row.items() if k != "decisions"} for row in bench["workers"]],
                width="stretch",
                hide_index=True,
            )

    t_left, t_right = st.columns(2, gap="medium")
    with t_left:
        with st.container(border=True):
            st.markdown('<p class="vg-section-title">Audit engine only</p>', unsafe_allow_html=True)
            st.dataframe(
                [{k: v for k, v in row.items() if k != "decisions"} for row in bench["engine"]],
                width="stretch",
                hide_index=True,
            )
    with t_right:
        with st.container(border=True):
            st.markdown('<p class="vg-section-title">Ingest + audit + SQLite</p>', unsafe_allow_html=True)
            st.dataframe(
                [{k: v for k, v in row.items() if k != "decisions"} for row in bench["pipeline"]],
                width="stretch",
                hide_index=True,
            )

    with st.container(border=True):
        st.markdown('<p class="vg-section-title">Persistence overhead</p>', unsafe_allow_html=True)
        st.dataframe(
            [{k: v for k, v in row.items() if k != "decisions"} for row in bench["persistence"]],
            width="stretch",
            hide_index=True,
        )


def page_about():
    page_header(
        "Architecture & Limitations",
        "Modular verification pipeline from schema validation through temporal checking, redaction, and hash-chained storage.",
        pills=[("Modular monolith", "navy"), ("SQLite WAL", "slate")],
    )

    with st.container(border=True):
        st.markdown('<p class="vg-section-title">Verification & audit pipeline</p>', unsafe_allow_html=True)
        st.graphviz_chart(
            """digraph {
              graph [bgcolor="transparent", pad="0.2", ranksep="0.45", nodesep="0.3"];
              rankdir=LR;
              node [shape=box, style="rounded,filled", fillcolor="#F8FAFC", color="#0F2942", fontname="Helvetica", fontsize=11, fontcolor="#0F172A"];
              edge [color="#475569", arrowsize=0.8];
              input [label="JSON / JSONL"];
              ingest [label="validate"];
              norm [label="normalise"];
              rules [label="rules", fillcolor="#EFF6FF", color="#1E3A8A"];
              model [label="contextual model", fillcolor="#FFFBEB", color="#B45309"];
              fsm [label="temporal verifier", fillcolor="#EFF6FF", color="#1E3A8A"];
              decide [label="decision engine", fillcolor="#0B1F3A", fontcolor="#FFFFFF"];
              redact [label="redact", fillcolor="#ECFDF5", color="#15803D"];
              db [label="SQLite (WAL)"];
              input -> ingest -> norm;
              norm -> rules; norm -> model; rules -> fsm;
              rules -> decide; model -> decide; fsm -> decide;
              decide -> redact -> db;
              db -> "dashboard"; db -> "API"; db -> "CLI";
            }""",
            width="stretch",
        )

    c_left, c_right = st.columns(2, gap="medium")
    with c_left:
        with st.container(border=True):
            st.markdown('<p class="vg-section-title">Known limitations</p>', unsafe_allow_html=True)
            st.markdown(
                """
- **Text transcripts only:** English text transcripts only; no audio, speech-to-text errors, or code-mixed speech.
- **Detection coverage:** Rules and a very small contextual model miss many paraphrases. `PASS` is not proof of safety.
- **Telemetry trust boundary:** Trusted events are only as trustworthy as the platform integration that sends them.
- **Integrity scope:** The audit hash chain is tamper-evident against naive edits only without an external anchor.
"""
            )
    with c_right:
        with st.container(border=True):
            st.markdown('<p class="vg-section-title">Reproducibility commands</p>', unsafe_allow_html=True)
            st.code(
                "python -m voiceguard demo\n"
                "python -m pytest --cov\n"
                "python -m voiceguard evaluate\n"
                "python -m voiceguard bench",
                language="bash",
            )

    with st.container(border=True):
        st.markdown('<p class="vg-section-title">Codebase structure & dependency graphs</p>', unsafe_allow_html=True)
        report, page = ROOT / "graphify-out" / "GRAPH_REPORT.md", ROOT / "graphify-out" / "graph.html"
        if report.is_file() and page.is_file():
            st.caption("Generated by Graphify (offline, code-only). Download the interactive graph and open it in a browser.")
            st.download_button(
                "Download interactive graph (graph.html)",
                page.read_bytes(),
                "voiceguard_graph.html",
                "text/html",
            )
            with st.expander("Graphify report"):
                st.markdown(report.read_text(encoding="utf-8"))
        else:
            st.info("The Graphify output is not present in this installation.")

        modules = ROOT / "docs" / "codegraph.md"
        if modules.is_file():
            with st.expander("Module import graph (standard-library AST view, not Graphify)"):
                edges = re.findall(r"^\s+(\w+) --> (\w+)$", modules.read_text(encoding="utf-8"), re.MULTILINE)
                st.graphviz_chart(
                    'digraph { graph [bgcolor="transparent"]; rankdir=LR; '
                    'node [shape=box, style="rounded,filled", fillcolor="#F8FAFC", color="#0F2942", fontname="Helvetica"]; '
                    + " ".join(f'"{a}" -> "{b}";' for a, b in edges)
                    + " }",
                    width="stretch",
                )


def render_sidebar(pages: dict):
    """Render institutional navy sidebar branding, mode indicator, navigation, and metadata."""
    reg = engine().registry
    env_badge = (
        '<div class="vg-env-pill vg-env-demo">● Demo mode · synthetic only</div>'
        if DEMO_MODE
        else '<div class="vg-env-pill vg-env-local">● Local audit console</div>'
    )
    st.sidebar.markdown(
        f"""
        <div class="vg-brand">
            <div class="vg-brand-icon">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#FFFFFF" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">
                    <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>
                    <path d="m9 12 2 2 4-4"/>
                </svg>
            </div>
            <div>
                <div class="vg-brand-title">VoiceGuard</div>
                <div class="vg-brand-sub">AI Voice Safety &amp; Invariant Audit</div>
            </div>
        </div>
        {env_badge}
        <div class="vg-nav-label">Navigation</div>
        """,
        unsafe_allow_html=True,
    )
    selected = st.sidebar.radio("Page", list(pages), label_visibility="collapsed")
    demo_note = " Free text &amp; uploads disabled." if DEMO_MODE else ""
    st.sidebar.markdown(
        f"""
        <div class="vg-sidebar-meta">
            <div><strong>Policy version:</strong> <code>{html.escape(reg.version)}</code></div>
            <div style="margin-top:4px;"><strong>Privacy:</strong> Evidence redacted at audit time.{demo_note}</div>
            <div style="margin-top:4px; color:#94A3B8;">Synthetic validation data only.</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    return selected


PAGES = {
    "Overview": page_overview,
    "Audit playground": page_playground,
    "Audit explorer": page_explorer,
    "Policies & invariants": page_policies,
    "Benchmarks": page_benchmarks,
    "Architecture": page_about,
}

inject_styles()
PAGES[render_sidebar(PAGES)]()
