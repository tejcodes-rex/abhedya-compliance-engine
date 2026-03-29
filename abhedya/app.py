"""
ABHEDYA - Sovereign Multi-Agent Ecosystem for Autonomous Compliance & Cyber-Remediation

Main Streamlit application providing the compliance dashboard and live demo.
"""

import json
import time
import sys
import os
from datetime import datetime
from pathlib import Path

import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from abhedya.agents.orchestrator import AbhedyaOrchestrator
from abhedya.agents.scout import ScoutAgent
from abhedya.agents.wraith import WraithAgent
from abhedya.utils.models import Severity, ViolationType, RemediationStatus
from abhedya.utils.llm_client import LLMClient

# ─── Page Config ───
st.set_page_config(
    page_title="ABHEDYA - Autonomous Compliance Shield",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── Custom CSS ───
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

    .main .block-container { padding-top: 1rem; max-width: 1400px; }

    .stMetric > div { background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
        padding: 1rem; border-radius: 10px; border: 1px solid #0f3460; }
    .stMetric label { color: #a8b2d1 !important; font-size: 0.85rem !important; }
    .stMetric > div > div > div { color: #ccd6f6 !important; }

    div[data-testid="stSidebar"] { background: linear-gradient(180deg, #0a0a1a 0%, #1a1a2e 100%); }
    div[data-testid="stSidebar"] .stMarkdown { color: #a8b2d1; }

    .critical-badge { background: #ff4444; color: white; padding: 2px 8px;
        border-radius: 4px; font-size: 0.75rem; font-weight: 600; }
    .high-badge { background: #ff8800; color: white; padding: 2px 8px;
        border-radius: 4px; font-size: 0.75rem; font-weight: 600; }
    .medium-badge { background: #ffcc00; color: black; padding: 2px 8px;
        border-radius: 4px; font-size: 0.75rem; font-weight: 600; }

    .agent-card { background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
        border: 1px solid #0f3460; border-radius: 12px; padding: 1.5rem; margin: 0.5rem 0; }

    .phase-active { border-left: 4px solid #00ff88; padding-left: 1rem; }
    .phase-complete { border-left: 4px solid #4caf50; padding-left: 1rem; opacity: 0.8; }
    .phase-pending { border-left: 4px solid #555; padding-left: 1rem; opacity: 0.5; }

    .code-block { background: #0d1117; border: 1px solid #30363d; border-radius: 8px;
        padding: 1rem; font-family: 'Fira Code', monospace; font-size: 0.85rem; }

    h1 { color: #ccd6f6 !important; }
    h2, h3 { color: #a8b2d1 !important; }
</style>
""", unsafe_allow_html=True)


def init_session_state():
    """Initialize Streamlit session state."""
    if "orchestrator" not in st.session_state:
        st.session_state.orchestrator = None
    if "report" not in st.session_state:
        st.session_state.report = None
    if "scan_running" not in st.session_state:
        st.session_state.scan_running = False
    if "scan_phase" not in st.session_state:
        st.session_state.scan_phase = "idle"
    if "infra_data" not in st.session_state:
        st.session_state.infra_data = None
    if "pii_scan_results" not in st.session_state:
        st.session_state.pii_scan_results = None


def load_default_infrastructure():
    """Load the sample infrastructure data."""
    infra_path = Path(__file__).parent / "data" / "sample_infra" / "infrastructure.json"
    if infra_path.exists():
        with open(infra_path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def render_sidebar():
    """Render the sidebar with system info and controls."""
    with st.sidebar:
        st.markdown("## 🛡️ ABHEDYA")
        st.markdown("*Sovereign Multi-Agent Compliance Shield*")
        st.markdown("---")

        st.markdown("### Agent Council")
        agents = [
            ("🔍", "Scout", "Legal Intelligence", "Regulatory RAG"),
            ("👁️", "Wraith", "Adversarial Auditor", "PII Detection"),
            ("🧠", "Strategist", "Reasoning Engine", "Risk Calculus"),
            ("⚔️", "Sentinel", "Remediation Agent", "Auto-Fix Generation"),
        ]

        for icon, name, role, capability in agents:
            phase = st.session_state.get("scan_phase", "idle")
            status = "🟢" if phase == name.lower() or (phase == "complete") else "⚫"
            st.markdown(f"{status} {icon} **{name}** — {role}")
            st.caption(f"   {capability}")

        st.markdown("---")

        st.markdown("### Regulatory Coverage")
        st.markdown("- 📜 DPDP Act 2023")
        st.markdown("- 🏦 RBI IT Governance")
        st.markdown("- 📊 SEBI Compliance")
        st.markdown("- 🔒 SOC2 / ISO 27001")

        st.markdown("---")
        st.markdown("### Architecture")
        st.markdown("- **Orchestration**: LangGraph")
        st.markdown("- **Vector DB**: ChromaDB")
        st.markdown("- **Inference**: Sovereign (Local)")
        st.markdown("- **PII Detection**: NER + Regex")

        st.markdown("---")
        st.caption("Team Abhedya | ET Gen AI Hackathon 2026")


def render_header():
    """Render the main header."""
    col1, col2 = st.columns([3, 1])
    with col1:
        st.markdown("# 🛡️ ABHEDYA")
        st.markdown("**Sovereign Multi-Agent Ecosystem for Autonomous Compliance & Cyber-Remediation**")
    with col2:
        st.markdown("")
        if st.session_state.report:
            score = st.session_state.report.overall_score
            color = "#00ff88" if score > 70 else "#ff8800" if score > 40 else "#ff4444"
            st.markdown(
                f'<div style="text-align:center; padding:1rem; background:linear-gradient(135deg,#1a1a2e,#16213e); '
                f'border-radius:12px; border:2px solid {color};">'
                f'<div style="color:{color}; font-size:2.5rem; font-weight:700;">{score:.0f}</div>'
                f'<div style="color:#a8b2d1; font-size:0.8rem;">COMPLIANCE SCORE</div></div>',
                unsafe_allow_html=True,
            )


def render_scan_controls():
    """Render scan controls and infrastructure selection."""
    st.markdown("---")

    col1, col2, col3 = st.columns([2, 2, 1])

    with col1:
        infra_source = st.selectbox(
            "Infrastructure Target",
            ["Sample: AcmeFin Technologies (Fintech)", "Upload Custom Infrastructure JSON"],
            key="infra_source",
        )

    with col2:
        scan_mode = st.selectbox(
            "Scan Mode",
            ["Full Autonomous Scan", "Observation Only (Read-Only)", "Alert Mode (Human Approval)"],
            key="scan_mode",
        )

    with col3:
        st.markdown("")
        st.markdown("")
        scan_clicked = st.button(
            "🚀 Launch Scan" if not st.session_state.scan_running else "⏳ Scanning...",
            type="primary",
            disabled=st.session_state.scan_running,
            use_container_width=True,
        )

    # Handle custom upload
    if infra_source == "Upload Custom Infrastructure JSON":
        uploaded = st.file_uploader("Upload infrastructure JSON", type=["json"])
        if uploaded:
            st.session_state.infra_data = json.load(uploaded)
            st.success("Infrastructure loaded!")

    return scan_clicked


def run_scan():
    """Execute the multi-agent compliance scan with live progress."""
    st.session_state.scan_running = True

    # Initialize ChromaDB (optional)
    chroma_collection = None
    try:
        import chromadb
        client = chromadb.Client()
        chroma_collection = client.get_or_create_collection(
            name="abhedya_regulations",
            metadata={"hnsw:space": "cosine"},
        )
    except Exception:
        pass

    # Initialize orchestrator
    orchestrator = AbhedyaOrchestrator(
        chroma_collection=chroma_collection,
    )

    # Load infrastructure
    if st.session_state.infra_data:
        orchestrator.load_infrastructure(infra_data=st.session_state.infra_data)
    else:
        orchestrator.load_infrastructure()

    st.session_state.orchestrator = orchestrator

    # Progress display
    progress_container = st.container()
    with progress_container:
        progress_bar = st.progress(0, text="Initializing Agent Council...")

        # Phase 1: Scout
        st.session_state.scan_phase = "scout"
        progress_bar.progress(10, text="🔍 Scout Agent: Analyzing regulatory landscape...")
        time.sleep(0.5)  # Visual feedback

        # Phase 2: Wraith
        progress_bar.progress(30, text="👁️ Wraith Agent: Scanning infrastructure for violations...")

        # Phase 3: Strategist
        progress_bar.progress(55, text="🧠 Strategist Agent: Computing risk scores & resolving conflicts...")

        # Phase 4: Sentinel
        progress_bar.progress(80, text="⚔️ Sentinel Agent: Generating remediation scripts...")

        # Execute full scan
        report = orchestrator.run_full_scan()
        st.session_state.report = report

        progress_bar.progress(100, text="✅ Scan Complete!")
        st.session_state.scan_phase = "complete"

    st.session_state.scan_running = False


def render_metrics_dashboard():
    """Render the key metrics dashboard."""
    report = st.session_state.report
    if not report:
        return

    st.markdown("### 📊 Compliance Overview")

    col1, col2, col3, col4, col5 = st.columns(5)

    with col1:
        st.metric("Total Violations", report.risk_summary.get("total_violations", 0))
    with col2:
        st.metric("🔴 Critical", report.risk_summary.get("critical", 0))
    with col3:
        st.metric("🟠 High", report.risk_summary.get("high", 0))
    with col4:
        st.metric("🤖 Auto-Fixable", report.risk_summary.get("auto_fixable", 0))
    with col5:
        st.metric("👤 Human Review", report.risk_summary.get("requires_human", 0))


def render_violations_chart():
    """Render violation charts."""
    report = st.session_state.report
    if not report or not report.violations:
        return

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("### Violations by Type")
        type_counts = {}
        for v in report.violations:
            type_counts[v.violation_type.value] = type_counts.get(v.violation_type.value, 0) + 1

        df_types = pd.DataFrame(
            list(type_counts.items()),
            columns=["Violation Type", "Count"],
        ).sort_values("Count", ascending=True)

        fig = px.bar(
            df_types, x="Count", y="Violation Type", orientation="h",
            color="Count",
            color_continuous_scale=["#0f3460", "#ff4444"],
        )
        fig.update_layout(
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
            font_color="#a8b2d1",
            showlegend=False,
            height=400,
            margin=dict(l=0, r=0, t=10, b=0),
        )
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.markdown("### Violations by Severity")
        severity_counts = {}
        for v in report.violations:
            severity_counts[v.severity.value] = severity_counts.get(v.severity.value, 0) + 1

        colors = {
            "critical": "#ff4444",
            "high": "#ff8800",
            "medium": "#ffcc00",
            "low": "#4caf50",
            "info": "#2196f3",
        }

        fig = go.Figure(data=[go.Pie(
            labels=list(severity_counts.keys()),
            values=list(severity_counts.values()),
            hole=0.4,
            marker_colors=[colors.get(s, "#666") for s in severity_counts.keys()],
            textinfo="label+value",
            textfont_size=14,
        )])
        fig.update_layout(
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
            font_color="#a8b2d1",
            showlegend=True,
            height=400,
            margin=dict(l=0, r=0, t=10, b=0),
        )
        st.plotly_chart(fig, use_container_width=True)


def render_risk_heatmap():
    """Render risk heatmap across assets."""
    report = st.session_state.report
    if not report or not report.violations:
        return

    st.markdown("### 🗺️ Risk Heatmap")

    # Build asset x violation type matrix
    assets = set()
    vtypes = set()
    risk_data = {}

    for v in report.violations:
        asset = v.location.split(".")[0] if "." in v.location else v.location
        assets.add(asset)
        vtypes.add(v.violation_type.value)
        key = (asset, v.violation_type.value)
        risk_data[key] = max(risk_data.get(key, 0), v.risk_score)

    assets = sorted(assets)
    vtypes = sorted(vtypes)

    z = [[risk_data.get((a, vt), 0) for vt in vtypes] for a in assets]

    fig = go.Figure(data=go.Heatmap(
        z=z,
        x=vtypes,
        y=assets,
        colorscale=[[0, "#0a0a1a"], [0.5, "#ff8800"], [1, "#ff4444"]],
        text=[[f"{val:.1f}" for val in row] for row in z],
        texttemplate="%{text}",
        textfont={"size": 11},
    ))
    fig.update_layout(
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font_color="#a8b2d1",
        height=350,
        margin=dict(l=0, r=0, t=10, b=0),
        xaxis=dict(tickangle=45),
    )
    st.plotly_chart(fig, use_container_width=True)


def render_violations_table():
    """Render the detailed violations table."""
    report = st.session_state.report
    if not report or not report.violations:
        return

    st.markdown("### 📋 Violation Details")

    # Filters
    col1, col2, col3 = st.columns(3)
    with col1:
        sev_filter = st.multiselect(
            "Filter by Severity",
            ["critical", "high", "medium", "low"],
            default=["critical", "high"],
        )
    with col2:
        type_filter = st.multiselect(
            "Filter by Type",
            list(set(v.violation_type.value for v in report.violations)),
        )
    with col3:
        status_filter = st.multiselect(
            "Filter by Status",
            list(set(v.remediation_status.value for v in report.violations)),
        )

    filtered = report.violations
    if sev_filter:
        filtered = [v for v in filtered if v.severity.value in sev_filter]
    if type_filter:
        filtered = [v for v in filtered if v.violation_type.value in type_filter]
    if status_filter:
        filtered = [v for v in filtered if v.remediation_status.value in status_filter]

    for v in filtered:
        severity_color = {
            "critical": "🔴",
            "high": "🟠",
            "medium": "🟡",
            "low": "🟢",
        }.get(v.severity.value, "⚪")

        status_icon = {
            "pending": "⏳",
            "in_progress": "🔄",
            "completed": "✅",
            "escalated": "🚨",
            "requires_human": "👤",
        }.get(v.remediation_status.value, "❓")

        with st.expander(
            f"{severity_color} **{v.id}** | {v.violation_type.value} | "
            f"`{v.location}` | Risk: {v.risk_score:.1f}/10 | {status_icon} {v.remediation_status.value}"
        ):
            col1, col2 = st.columns([2, 1])
            with col1:
                st.markdown(f"**Description:** {v.description}")
                st.markdown(f"**Regulation:** {v.regulatory_reference}")
                if v.pii_findings:
                    st.markdown(f"**PII Found:** {len(v.pii_findings)} instances")
                    for pii in v.pii_findings:
                        st.markdown(f"  - `{pii.location}` ({pii.pii_type}) — {pii.encryption_status}")
            with col2:
                st.markdown(f"**Severity:** {v.severity.value.upper()}")
                st.markdown(f"**Risk Score:** {v.risk_score:.1f}/10")
                st.markdown(f"**Detected by:** {v.detected_by.value}")
                st.markdown(f"**Status:** {v.remediation_status.value}")

            if v.remediation_action:
                st.markdown("---")
                st.markdown("**Remediation Plan:**")
                st.code(v.remediation_action, language="text")


def render_remediation_scripts():
    """Render generated remediation scripts."""
    orchestrator = st.session_state.orchestrator
    if not orchestrator:
        return

    scripts = orchestrator.get_state().get("remediation_scripts", [])
    if not scripts:
        return

    st.markdown("### ⚔️ Generated Remediation Scripts")

    tab_scripts, tab_decisions = st.tabs(["🤖 Automated Scripts", "👤 Decision Packages"])

    with tab_scripts:
        auto_scripts = [s for s in scripts if s["type"] == "script"]
        if not auto_scripts:
            st.info("No automated scripts generated.")
        for script in auto_scripts:
            severity_icon = {"critical": "🔴", "high": "🟠", "medium": "🟡"}.get(
                script.get("severity", ""), "⚪"
            )
            with st.expander(
                f"{severity_icon} {script['filename']} — {script['description']}"
            ):
                st.code(script["content"], language=script.get("language", "text"))
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.caption(f"Violation: {script['violation_id']}")
                with col2:
                    st.caption(f"Type: {script['violation_type']}")
                with col3:
                    if script.get("requires_review"):
                        st.warning("⚠️ Requires review before execution")

    with tab_decisions:
        decision_pkgs = [s for s in scripts if s["type"] == "decision_package"]
        if not decision_pkgs:
            st.info("No decisions pending.")
        for pkg in decision_pkgs:
            with st.expander(
                f"🚨 {pkg['violation_id']} — {pkg['description']} (Urgency: {pkg.get('urgency', 'HIGH')})"
            ):
                st.code(pkg["content"], language="text")


def render_agent_deliberation():
    """Render the agent deliberation log."""
    orchestrator = st.session_state.orchestrator
    if not orchestrator:
        return

    st.markdown("### 🧠 Agent Council Deliberation Log")

    deliberation = orchestrator.get_agent_deliberation_text()
    if deliberation:
        st.markdown(deliberation)

    # Phase log timeline
    phase_log = orchestrator.get_phase_log()
    if phase_log:
        st.markdown("### ⏱️ Execution Timeline")
        for entry in phase_log:
            phase_icon = {
                "scout": "🔍",
                "wraith": "👁️",
                "strategist": "🧠",
                "sentinel": "⚔️",
                "complete": "✅",
            }.get(entry["phase"], "📌")
            st.markdown(f"{phase_icon} **[{entry['phase'].upper()}]** {entry['message']}")


def render_pii_scanner():
    """Render the interactive PII scanner tool."""
    st.markdown("### 🔎 Live PII Scanner")
    st.markdown("Paste any text to detect PII patterns (Aadhaar, PAN, Phone, Email, etc.)")

    sample_text = st.text_area(
        "Enter text to scan for PII:",
        value=(
            "Customer Rajesh Kumar (ID: 12345) called from +91-9876543210 regarding "
            "loan application. Aadhaar: 1234 5678 9012, PAN: ABCDE1234F. "
            "Email: rajesh.kumar@email.com. He mentioned his bank account "
            "IFSC: SBIN0001234 and wants statement sent to his address in Mumbai."
        ),
        height=120,
    )

    if st.button("🔍 Scan for PII", type="primary"):
        wraith = WraithAgent()
        findings = wraith.scan_text_for_pii(sample_text)

        if findings:
            st.error(f"⚠️ Found {len(findings)} PII instances!")
            for f in findings:
                st.markdown(f"- **{f.pii_type}**: {f.context}")

            # Show masked version
            st.markdown("**Masked Version:**")
            masked = sample_text
            import re
            for pii_type, config in wraith.pii_patterns.items():
                masked = re.sub(config["pattern"], f"[{pii_type.upper()}_REDACTED]", masked)
            st.code(masked)
        else:
            st.success("✅ No PII detected!")


def render_architecture_diagram():
    """Render the system architecture."""
    st.markdown("### 🏗️ System Architecture")

    st.markdown("""
    ```
    ┌─────────────────────────────────────────────────────────────────┐
    │                     ABHEDYA AGENT COUNCIL                       │
    │                                                                 │
    │  ┌──────────┐    ┌──────────┐    ┌───────────┐    ┌──────────┐ │
    │  │  SCOUT   │───▶│  WRAITH  │───▶│STRATEGIST │───▶│ SENTINEL │ │
    │  │  Legal   │    │ Auditor  │    │  Reasoner │    │ Remediator│ │
    │  │  Intel   │    │          │    │           │    │          │ │
    │  └────┬─────┘    └────┬─────┘    └─────┬─────┘    └────┬─────┘ │
    │       │               │                │               │       │
    │  ┌────▼─────┐    ┌────▼─────┐    ┌─────▼─────┐   ┌────▼─────┐ │
    │  │ChromaDB  │    │NER + PII │    │  LLM /    │   │  Script  │ │
    │  │  RAG     │    │Detection │    │ Reasoning │   │Generator │ │
    │  └──────────┘    └──────────┘    └───────────┘   └──────────┘ │
    │                                                                 │
    │  ┌────────────────── LangGraph Orchestrator ──────────────────┐ │
    │  │  State Management │ Agent Communication │ Workflow Control │ │
    │  └───────────────────────────────────────────────────────────┘ │
    │                                                                 │
    │  ┌──────────────── Zero-Knowledge Auditing ──────────────────┐ │
    │  │  Metadata Analysis │ Schema Inspection │ No Data Access   │ │
    │  └───────────────────────────────────────────────────────────┘ │
    └─────────────────────────────────────────────────────────────────┘
                                    │
                    ┌───────────────┼───────────────┐
                    ▼               ▼               ▼
            ┌──────────┐    ┌──────────┐    ┌──────────┐
            │ Databases│    │   APIs   │    │ Services │
            │ Storage  │    │ Endpoints│    │ ML Pipes │
            └──────────┘    └──────────┘    └──────────┘
    ```
    """)


def render_regulatory_search():
    """Render the regulatory knowledge base search."""
    st.markdown("### 📜 Regulatory Knowledge Base (RAG)")

    query = st.text_input(
        "Search regulatory requirements:",
        placeholder="e.g., data retention requirements, encryption standards, consent withdrawal",
    )

    if query:
        scout = ScoutAgent()
        results = scout.query_regulation(query)

        if results:
            for r in results:
                with st.expander(f"📄 {r['source']} (Relevance: {r['relevance']:.0%})"):
                    st.markdown(r["text"])
        else:
            st.info("No results found. Try different keywords.")


def render_compliance_chat():
    """Render the AI compliance advisor chat."""
    st.markdown("### 💬 Compliance Advisor (AI-Powered)")

    # Initialize LLM
    llm = LLMClient()

    if llm.is_available:
        st.caption(f"Connected to: {llm.model_info}")
    else:
        st.info(
            "Set `GOOGLE_API_KEY` environment variable or run Ollama locally "
            "for AI-powered responses. Currently using rule-based mode."
        )

    # Chat history
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    # Display chat history
    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # Chat input
    user_input = st.chat_input("Ask about compliance (e.g., 'What are DPDP Act penalties?')")

    if user_input:
        st.session_state.chat_history.append({"role": "user", "content": user_input})
        with st.chat_message("user"):
            st.markdown(user_input)

        # Get regulatory context via RAG
        scout = ScoutAgent()
        rag_results = scout.query_regulation(user_input)
        context = "\n".join(r["text"] for r in rag_results[:3]) if rag_results else ""

        # Build response
        if llm.is_available:
            prompt = f"""You are ABHEDYA's compliance advisor AI, specializing in Indian data protection regulations.

REGULATORY CONTEXT (from knowledge base):
{context}

SCAN RESULTS CONTEXT:
{_get_scan_context()}

USER QUESTION: {user_input}

Provide a clear, actionable answer focused on Indian regulatory compliance (DPDP Act 2023, RBI, SEBI).
Include specific section references when possible. Keep the response concise."""

            response = llm.generate(prompt)
        else:
            # Rule-based response using RAG context
            if context:
                response = f"**Based on the regulatory knowledge base:**\n\n{context}"
            else:
                response = _rule_based_chat_response(user_input)

        st.session_state.chat_history.append({"role": "assistant", "content": response})
        with st.chat_message("assistant"):
            st.markdown(response)


def _get_scan_context() -> str:
    """Get summary of current scan results for chat context."""
    report = st.session_state.get("report")
    if not report:
        return "No scan has been run yet."

    return (
        f"Compliance Score: {report.overall_score:.0f}/100\n"
        f"Total Violations: {report.risk_summary.get('total_violations', 0)}\n"
        f"Critical: {report.risk_summary.get('critical', 0)}, "
        f"High: {report.risk_summary.get('high', 0)}\n"
        f"Top violations: " + ", ".join(
            v.violation_type.value for v in report.violations[:5]
        )
    )


def _rule_based_chat_response(query: str) -> str:
    """Generate rule-based response when LLM is unavailable."""
    query_lower = query.lower()

    if "penalty" in query_lower or "fine" in query_lower:
        return (
            "**DPDP Act 2023 Penalties:**\n\n"
            "- Failure to protect data / data breach: Up to **₹250 crore**\n"
            "- Non-compliance with children's data provisions: Up to **₹200 crore**\n"
            "- Failure to notify breach: Up to **₹200 crore**\n"
            "- Significant Data Fiduciary non-compliance: Up to **₹150 crore**\n\n"
            "**RBI Penalties:**\n"
            "- Data localization violation: **₹5 crore** + license risk\n"
            "- Cybersecurity control failure: **₹2 crore** + restrictions"
        )
    elif "consent" in query_lower:
        return (
            "**DPDP Act Consent Requirements (Sections 4-6):**\n\n"
            "Consent must be:\n"
            "- **Free** — no coercion or bundling\n"
            "- **Specific** — limited to stated purpose\n"
            "- **Informed** — clear notice in plain language\n"
            "- **Unconditional** — no preconditions\n"
            "- **Unambiguous** — clear affirmative action\n\n"
            "Data Principal can **withdraw consent at any time**. "
            "Data must be erased upon withdrawal."
        )
    elif "encryption" in query_lower or "encrypt" in query_lower:
        return (
            "**Encryption Requirements:**\n\n"
            "- **DPDP Act Section 8(2):** Reasonable security safeguards required\n"
            "- All personal data encrypted at rest (AES-256 recommended)\n"
            "- TLS 1.3 for data in transit\n"
            "- Key management system (KMS) required\n"
            "- Annual key rotation\n"
            "- **RBI:** Additional requirements for payment data encryption"
        )
    elif "aadhaar" in query_lower or "pii" in query_lower:
        return (
            "**PII Protection Requirements:**\n\n"
            "Under DPDP Act, all personal data (Aadhaar, PAN, phone, email, etc.) must be:\n"
            "- Encrypted at rest and in transit\n"
            "- Masked in API responses (show only last 4 digits)\n"
            "- Subject to access control (RBAC)\n"
            "- Covered by consent records\n"
            "- Discoverable via automated PII scanning\n"
            "- Erasable upon consent withdrawal\n\n"
            "ABHEDYA's Wraith agent can detect dark PII across your infrastructure."
        )
    else:
        return (
            "I can help with questions about:\n"
            "- **DPDP Act 2023** — consent, penalties, data rights\n"
            "- **RBI Guidelines** — data localization, cybersecurity, audit trails\n"
            "- **SEBI Compliance** — KYC, trading data retention\n"
            "- **PII Protection** — encryption, masking, detection\n\n"
            "Try asking about specific regulations or compliance requirements. "
            "For best results, set up a Gemini API key or Ollama for AI-powered responses."
        )


# ─── Main App ───
def main():
    init_session_state()
    render_sidebar()
    render_header()

    # Scan controls
    scan_clicked = render_scan_controls()

    if scan_clicked:
        run_scan()
        st.rerun()

    # Main content tabs
    if st.session_state.report:
        tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs([
            "📊 Dashboard",
            "📋 Violations",
            "⚔️ Remediation",
            "🧠 Agent Log",
            "🔎 PII Scanner",
            "📜 Reg. Search",
            "💬 AI Advisor",
        ])

        with tab1:
            render_metrics_dashboard()
            render_violations_chart()
            render_risk_heatmap()

        with tab2:
            render_violations_table()

        with tab3:
            render_remediation_scripts()

        with tab4:
            render_agent_deliberation()
            render_architecture_diagram()

        with tab5:
            render_pii_scanner()

        with tab6:
            render_regulatory_search()

        with tab7:
            render_compliance_chat()

    else:
        # Landing page
        st.markdown("---")

        col1, col2, col3, col4 = st.columns(4)

        with col1:
            st.markdown("""
            #### 🔍 Scout Agent
            **Legal Intelligence**

            RAG-powered regulatory knowledge base covering DPDP Act 2023,
            RBI guidelines, and SEBI compliance. Translates law into
            engineering requirements.
            """)

        with col2:
            st.markdown("""
            #### 👁️ Wraith Agent
            **Adversarial Auditor**

            Continuous infrastructure scanning with NER-based PII detection.
            Identifies dark PII, shadow AI data leaks, and encryption gaps
            across databases, APIs, and services.
            """)

        with col3:
            st.markdown("""
            #### 🧠 Strategist Agent
            **Reasoning Engine**

            Advanced risk calculus with conflict resolution. Weighs
            competing constraints and generates prioritized remediation
            plans with business impact analysis.
            """)

        with col4:
            st.markdown("""
            #### ⚔️ Sentinel Agent
            **Remediation Engine**

            Auto-generates fix scripts (SQL, Python) for detected violations.
            Creates executive decision packages for items requiring
            human judgment.
            """)

        st.markdown("---")

        # Quick demo sections
        col1, col2 = st.columns(2)

        with col1:
            render_pii_scanner()

        with col2:
            render_regulatory_search()

        render_architecture_diagram()


if __name__ == "__main__":
    main()
