"""ABHEDYA Multi-Agent Orchestrator using LangGraph.

Implements the Council of Agents architecture where Scout, Wraith,
Strategist, and Sentinel agents collaborate through structured workflows.
Integrates tamper-evident audit trail and LangGraph-based orchestration.
"""

from __future__ import annotations
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any, TypedDict

from ..utils.models import (
    AgentMessage, AgentRole, ComplianceReport, Severity, Violation, ViolationType
)
from ..utils.audit import AuditTrail
from .scout import ScoutAgent
from .wraith import WraithAgent
from .strategist import StrategistAgent
from .sentinel import SentinelAgent


class AgentState(TypedDict):
    """State shared between agents in the graph."""
    infrastructure: dict
    scout_messages: list[AgentMessage]
    violations: list[Violation]
    strategist_analysis: list[AgentMessage]
    remediation_scripts: list[dict]
    compliance_report: ComplianceReport | None
    current_phase: str
    phase_log: list[dict]


class AbhedyaOrchestrator:
    """
    Multi-agent orchestrator implementing the Council of Agents pattern.

    Uses LangGraph for workflow orchestration with conditional edges and
    feedback loops. Falls back to sequential execution if LangGraph fails.
    """

    def __init__(self, chroma_collection=None, llm_client=None):
        self.scout = ScoutAgent(chroma_collection=chroma_collection)
        self.wraith = WraithAgent()
        self.strategist = StrategistAgent(llm_client=llm_client)
        self.sentinel = SentinelAgent(llm_client=llm_client)
        self.audit = AuditTrail()
        self._chroma_collection = chroma_collection
        self._llm_client = llm_client

        self._state: AgentState = {
            "infrastructure": {},
            "scout_messages": [],
            "violations": [],
            "strategist_analysis": [],
            "remediation_scripts": [],
            "compliance_report": None,
            "current_phase": "idle",
            "phase_log": [],
        }

        self._callbacks: list = []

    def add_callback(self, callback):
        """Add a callback for real-time status updates."""
        self._callbacks.append(callback)

    def _notify(self, phase: str, message: str, data: dict = None):
        """Notify callbacks of progress."""
        entry = {
            "phase": phase,
            "message": message,
            "timestamp": datetime.now().isoformat(),
            "data": data or {},
        }
        self._state["phase_log"].append(entry)
        for cb in self._callbacks:
            try:
                cb(entry)
            except Exception:
                pass

    def load_infrastructure(self, infra_path: str | Path = None, infra_data: dict = None) -> dict:
        """Load infrastructure data from file or dict."""
        if infra_data:
            self._state["infrastructure"] = infra_data
        elif infra_path:
            path = Path(infra_path)
            if path.exists():
                with open(path, "r", encoding="utf-8") as f:
                    self._state["infrastructure"] = json.load(f)
        else:
            # Load default sample infrastructure
            default_path = (
                Path(__file__).parent.parent / "data" / "sample_infra" / "infrastructure.json"
            )
            if default_path.exists():
                with open(default_path, "r", encoding="utf-8") as f:
                    self._state["infrastructure"] = json.load(f)

        return self._state["infrastructure"]

    def run_full_scan(self, progress_callback=None) -> ComplianceReport:
        """
        Execute the full multi-agent compliance scan workflow.

        Attempts LangGraph-based execution first for real-time streaming.
        Falls back to sequential execution if LangGraph fails.
        """
        if progress_callback:
            self.add_callback(progress_callback)

        start_time = time.time()
        self.audit.log("scan_start", "Orchestrator", "Full compliance scan initiated",
                       {"infrastructure_loaded": bool(self._state["infrastructure"])})

        # Try LangGraph first
        try:
            return self._run_with_langgraph(start_time)
        except Exception as e:
            self.audit.log("langgraph_fallback", "Orchestrator",
                           f"LangGraph execution failed, using sequential fallback: {e}",
                           {"error": str(e)})
            self._notify("system", f"LangGraph unavailable ({e}), using sequential pipeline.")
            return self._run_sequential(start_time)

    def _run_with_langgraph(self, start_time: float) -> ComplianceReport:
        """Execute scan using LangGraph with streaming progress."""
        from .langgraph_workflow import run_workflow, LANGGRAPH_AVAILABLE

        if not LANGGRAPH_AVAILABLE:
            raise ImportError("LangGraph not installed")

        self._notify("system", "Using LangGraph orchestration with conditional routing.")

        def lg_progress(event):
            phase = event.get("phase", "unknown")
            self._notify(phase, event.get("message", f"{phase} processing..."))

        # Phase 1: Scout
        self._state["current_phase"] = "scout"
        self._notify("scout", "Scout agent initializing regulatory knowledge base...")

        # Phase 2-4: Run through LangGraph
        self._notify("wraith", "Wraith agent scanning infrastructure for violations...")

        result = run_workflow(
            infrastructure=self._state["infrastructure"],
            chroma_collection=self._chroma_collection,
            llm_client=self._llm_client,
            progress_callback=lg_progress,
        )

        # Extract results from LangGraph state
        violations = result.get("violation_objects", [])
        deliberation = result.get("deliberation_log", [])
        scripts = result.get("remediation_scripts", [])
        confidence = result.get("confidence", 0.5)

        # Update internal state
        self._state["violations"] = violations
        self._state["scout_messages"] = result.get("scout_messages", [])
        self._state["strategist_analysis"] = deliberation
        self._state["remediation_scripts"] = scripts

        # Log phases
        self._notify("scout", f"Scout analysis complete. {len(result.get('scout_findings', []))} regulatory findings.",
                     {"findings": len(result.get("scout_findings", []))})
        self._notify("wraith", f"Wraith scan complete. {len(violations)} violations detected.",
                     {"violations": len(violations)})
        self._notify("strategist", f"Strategist analysis complete. Confidence: {confidence:.2f}. "
                     f"Escalations: {len(result.get('escalated_violations', []))}.",
                     {"confidence": confidence, "escalations": len(result.get("escalated_violations", []))})
        self._notify("sentinel", f"Sentinel complete. Generated {len(scripts)} remediation actions.",
                     {"scripts": len(scripts)})

        # Check if feedback loop was triggered
        iteration = result.get("iteration", 0)
        if iteration > 0:
            self._notify("system", f"Feedback loop triggered: Scout re-analyzed {iteration} time(s) "
                         f"due to low confidence threshold.")

        # Merge LangGraph audit trail entries
        lg_audit = result.get("audit_trail", [])
        for entry in lg_audit:
            if isinstance(entry, dict):
                self.audit.log(
                    entry.get("event_type", "langgraph"),
                    entry.get("agent", "LangGraph"),
                    entry.get("action", ""),
                    entry.get("details", {}),
                )

        # Compile report
        elapsed = time.time() - start_time
        self._state["current_phase"] = "complete"

        report = self._compile_report(violations, deliberation, scripts, elapsed, confidence)
        self._state["compliance_report"] = report

        self.audit.log("scan_complete", "Orchestrator",
                       f"Scan complete. Score: {report.overall_score:.1f}. Duration: {elapsed:.1f}s",
                       {"score": report.overall_score, "duration": elapsed})

        self._notify("complete",
                     f"Full scan complete in {elapsed:.1f}s. "
                     f"Compliance score: {report.overall_score:.1f}/100",
                     {"elapsed": elapsed, "score": report.overall_score})

        return report

    def _run_sequential(self, start_time: float) -> ComplianceReport:
        """Fallback: Execute the sequential 4-phase pipeline."""
        # Phase 1: Scout - Regulatory Analysis
        self._state["current_phase"] = "scout"
        self._notify("scout", "Scout agent initializing regulatory knowledge base...")

        self.scout.build_knowledge_base()
        scout_messages = self.scout.analyze_infrastructure(self._state["infrastructure"])
        self._state["scout_messages"] = scout_messages

        self.audit.log("agent_complete", "Scout",
                       f"Regulatory analysis complete: {len(scout_messages)} findings",
                       {"findings_count": len(scout_messages)})

        self._notify("scout",
                     f"Scout analysis complete. {len(scout_messages)} regulatory findings.",
                     {"findings": len(scout_messages)})

        # Phase 2: Wraith - Infrastructure Scanning
        self._state["current_phase"] = "wraith"
        self._notify("wraith", "Wraith agent scanning infrastructure for violations...")

        violations = self.wraith.scan_infrastructure(self._state["infrastructure"])
        self._state["violations"] = violations
        scan_summary = self.wraith.get_scan_summary()

        self.audit.log("agent_complete", "Wraith",
                       f"Scan complete: {scan_summary['total_violations']} violations",
                       scan_summary)

        self._notify("wraith",
                     f"Wraith scan complete. {scan_summary['total_violations']} violations detected. "
                     f"Critical: {scan_summary['critical_count']}, High: {scan_summary['high_count']}",
                     {"summary": scan_summary})

        # Phase 3: Strategist - Risk Analysis & Prioritization
        self._state["current_phase"] = "strategist"
        self._notify("strategist", "Strategist agent analyzing violations and computing risk scores...")

        analyzed_violations, deliberation, confidence = self.strategist.analyze_violations(
            violations, scout_messages
        )
        self._state["violations"] = analyzed_violations
        self._state["strategist_analysis"] = deliberation

        self.audit.log("agent_complete", "Strategist",
                       f"Analysis complete. Confidence: {confidence:.2f}",
                       {"confidence": confidence,
                        "escalations": len(self.strategist.escalated_violations)})

        self._notify("strategist",
                     f"Strategist analysis complete. {len(deliberation)} deliberation entries. "
                     f"Confidence: {confidence:.2f}.",
                     {"deliberations": len(deliberation), "confidence": confidence})

        # Phase 4: Sentinel - Remediation
        self._state["current_phase"] = "sentinel"
        self._notify("sentinel", "Sentinel agent generating remediation scripts...")

        scripts = self.sentinel.execute_remediation(analyzed_violations)
        self._state["remediation_scripts"] = scripts

        self.audit.log("agent_complete", "Sentinel",
                       f"Generated {len(scripts)} remediation actions",
                       {"scripts_count": len(scripts)})

        self._notify("sentinel",
                     f"Sentinel complete. Generated {len(scripts)} remediation actions.",
                     {"scripts": len(scripts)})

        # Compile final report
        elapsed = time.time() - start_time
        self._state["current_phase"] = "complete"

        report = self._compile_report(analyzed_violations, deliberation, scripts, elapsed, confidence)
        self._state["compliance_report"] = report

        self.audit.log("scan_complete", "Orchestrator",
                       f"Scan complete. Score: {report.overall_score:.1f}. Duration: {elapsed:.1f}s",
                       {"score": report.overall_score, "duration": elapsed})

        self._notify("complete",
                     f"Full scan complete in {elapsed:.1f}s. "
                     f"Compliance score: {report.overall_score:.1f}/100",
                     {"elapsed": elapsed, "score": report.overall_score})

        return report

    def _compile_report(
        self,
        violations: list[Violation],
        deliberation: list[AgentMessage],
        scripts: list[dict],
        elapsed: float,
        confidence: float = 0.6,
    ) -> ComplianceReport:
        """Compile the final compliance report with impact quantification."""
        # Calculate compliance score (100 = fully compliant)
        # Uses percentage-based model normalized against max possible deductions
        # so the score is never 0 unless every violation is maximally critical
        if not violations:
            score = 100.0
        else:
            severity_weights = {
                Severity.CRITICAL: 15,
                Severity.HIGH: 8,
                Severity.MEDIUM: 3,
                Severity.LOW: 1,
                Severity.INFO: 0,
            }
            total_deductions = sum(severity_weights.get(v.severity, 0) for v in violations)
            # Max possible: if ALL violations were CRITICAL severity
            max_possible_deductions = len(violations) * severity_weights[Severity.CRITICAL]
            if max_possible_deductions > 0:
                score = 100.0 * (1.0 - (total_deductions / max_possible_deductions))
            else:
                score = 100.0
            score = max(0.0, score)

        # Generate recommendations
        recommendations = self._generate_recommendations(violations)

        # Calculate per-violation penalty exposure
        penalty_map = {
            ViolationType.PII_EXPOSURE: 250,
            ViolationType.CONSENT_MISSING: 200,
            ViolationType.ENCRYPTION_GAP: 250,
            ViolationType.CROSS_BORDER: 5,
            ViolationType.SHADOW_AI: 250,
            ViolationType.DATA_RETENTION: 200,
            ViolationType.AUDIT_TRAIL: 5,
            ViolationType.ACCESS_CONTROL: 2,
            ViolationType.DATA_MINIMIZATION: 200,
            ViolationType.PURPOSE_LIMITATION: 200,
        }
        penalty_exposure = sum(
            penalty_map.get(v.violation_type, 0) for v in violations
            if v.severity in (Severity.CRITICAL, Severity.HIGH)
        )
        max_penalty = max(
            (penalty_map.get(v.violation_type, 0) for v in violations),
            default=0,
        )

        # --- Impact Quantification Methodology ---
        # Manual audit hours: severity-based estimates per compliance audit item.
        # Industry standard: ISACA COBIT framework audit effort estimates
        #   CRITICAL=8hrs, HIGH=4hrs, MEDIUM=2hrs, LOW=1hr
        # Consultant rate: Big 4 India compliance audit rates: Rs.2000-5000/hr,
        #   using median Rs.3000/hr
        # Time comparison: direct hours comparison (manual vs automated) rather
        #   than percentage, which is more transparent for stakeholders.
        # Penalty exposure: shows both max single penalty (since penalties aren't
        #   always additive across violations) and cumulative worst-case.

        SEVERITY_AUDIT_HOURS = {
            Severity.CRITICAL: 8,
            Severity.HIGH: 4,
            Severity.MEDIUM: 2,
            Severity.LOW: 1,
            Severity.INFO: 0,
        }
        # Big 4 India compliance audit rates: Rs.2000-5000/hr, using median Rs.3000/hr
        CONSULTANT_RATE_INR = 3000

        auto_fixable = len([s for s in scripts if s.get("type") == "script"])
        requires_human = len([s for s in scripts if s.get("type") == "decision_package"])

        manual_audit_hours = sum(
            SEVERITY_AUDIT_HOURS.get(v.severity, 0) for v in violations
        )
        automated_minutes = round(elapsed / 60, 2)
        manual_cost_per_quarter = manual_audit_hours * CONSULTANT_RATE_INR
        annual_savings_lakhs = (manual_cost_per_quarter * 4) / 100000
        risk_reduction_pct = (auto_fixable / max(len(violations), 1)) * 100

        # Risk summary with impact metrics
        risk_summary = {
            "total_violations": len(violations),
            "critical": len([v for v in violations if v.severity == Severity.CRITICAL]),
            "high": len([v for v in violations if v.severity == Severity.HIGH]),
            "medium": len([v for v in violations if v.severity == Severity.MEDIUM]),
            "auto_fixable": auto_fixable,
            "requires_human": requires_human,
            "scan_duration_seconds": elapsed,
            # Penalty exposure: max single penalty and cumulative worst-case
            "max_single_penalty_crore": max_penalty,
            "cumulative_penalty_exposure_crore": penalty_exposure,
            # Time comparison: manual effort vs automated scan duration
            "manual_audit_hours": manual_audit_hours,
            "automated_scan_minutes": automated_minutes,
            "time_comparison": (
                f"Manual: {manual_audit_hours}+ hours, "
                f"Automated: <1 minute"
                if automated_minutes < 1
                else f"Manual: {manual_audit_hours}+ hours, "
                     f"Automated: {automated_minutes} minutes"
            ),
            "annual_savings_lakhs": round(annual_savings_lakhs, 1),
            "risk_reduction_percent": round(risk_reduction_pct, 1),
            "analysis_confidence": round(confidence, 2),
            "escalated_count": len([v for v in violations if v.escalation_target]),
            "needs_verification_count": len([v for v in violations if v.needs_verification]),
            "llm_model": self._llm_client.model_info if self._llm_client else "No LLM (rule-based mode)",
            "llm_findings_count": len([v for v in violations if v.id.startswith("LLM-")]),
        }

        return ComplianceReport(
            generated_at=datetime.now(),
            overall_score=score,
            violations=violations,
            agent_deliberations=(
                self._state.get("scout_messages", [])
                + [AgentMessage(
                    sender=AgentRole.WRAITH,
                    content=f"Infrastructure scan complete. Detected {len(violations)} violations "
                            f"across {len(set(v.location for v in violations))} locations. "
                            f"Confidence range: {min((v.confidence for v in violations), default=0):.2f}"
                            f"-{max((v.confidence for v in violations), default=0):.2f}.",
                    metadata={"scan_summary": True},
                )]
                + deliberation
                + self.sentinel.execution_log
            ),
            recommendations=recommendations,
            risk_summary=risk_summary,
        )

    def _generate_recommendations(self, violations: list[Violation]) -> list[str]:
        """Generate prioritized recommendations."""
        recs = []

        critical_types = set(v.violation_type for v in violations if v.severity == Severity.CRITICAL)

        if ViolationType.CROSS_BORDER in critical_types:
            recs.append(
                "IMMEDIATE: Disable cross-region replication to non-India regions. "
                "This is an active RBI data localization violation with license risk."
            )

        if ViolationType.SHADOW_AI in critical_types:
            recs.append(
                "IMMEDIATE: Deploy DLP rules to block unauthorized AI tool usage. "
                "Active data exfiltration risk via Shadow AI channels."
            )

        if ViolationType.ENCRYPTION_GAP in critical_types:
            recs.append(
                "URGENT (48h): Encrypt all PII columns. Multiple fields containing "
                "Aadhaar, PAN, and contact data are stored in plaintext."
            )

        if ViolationType.CONSENT_MISSING in critical_types:
            recs.append(
                "URGENT (7d): Address consent gaps for legacy records. "
                "Launch consent re-collection campaign or anonymize affected records."
            )

        if ViolationType.PII_EXPOSURE in set(v.violation_type for v in violations):
            recs.append(
                "HIGH (7d): Deploy PII masking middleware across all API endpoints. "
                "Multiple endpoints return unmasked Aadhaar and PAN numbers."
            )

        if ViolationType.AUDIT_TRAIL in set(v.violation_type for v in violations):
            recs.append(
                "HIGH (14d): Implement comprehensive audit logging with tamper-evident "
                "storage. RBI requires 5-year retention for financial transaction logs."
            )

        if ViolationType.ACCESS_CONTROL in set(v.violation_type for v in violations):
            recs.append(
                "IMPORTANT (30d): Harden access controls - enforce MFA, revoke "
                "over-privileged service accounts, implement quarterly access reviews."
            )

        # Escalation-specific recommendations
        escalated = [v for v in violations if v.escalation_target]
        if escalated:
            targets = set(v.escalation_target for v in escalated)
            recs.append(
                f"ESCALATED: {len(escalated)} violation(s) escalated to {', '.join(targets)}. "
                f"Awaiting human decision before automated remediation can proceed."
            )

        recs.append(
            "PLANNED: Establish continuous compliance monitoring using ABHEDYA "
            "in production to prevent violation recurrence."
        )

        return recs

    def get_state(self) -> AgentState:
        """Get current orchestrator state."""
        return self._state

    def get_phase_log(self) -> list[dict]:
        """Get the execution phase log."""
        return self._state["phase_log"]

    def get_agent_deliberation_text(self) -> str:
        """Get formatted agent deliberation log."""
        lines = []
        for msg in self._state.get("strategist_analysis", []):
            lines.append(f"[{msg.sender.value}] {msg.content}")
        for msg in self.sentinel.execution_log:
            lines.append(f"[{msg.sender.value}] {msg.content}")
        return "\n\n".join(lines)
