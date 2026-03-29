"""LangGraph-based workflow for ABHEDYA multi-agent system.

Implements a real LangGraph state graph with:
- Conditional edges (confidence-based routing)
- Feedback loops (low confidence → re-scan)
- Escalation node for critical violations
- Error recovery with degraded-mode execution
- Audit trail integration
"""

from __future__ import annotations
import json
import traceback
from typing import Annotated, TypedDict
from pathlib import Path

try:
    from langgraph.graph import StateGraph, END
    LANGGRAPH_AVAILABLE = True
except ImportError:
    LANGGRAPH_AVAILABLE = False

from ..utils.models import AgentMessage, AgentRole, Severity, Violation, ComplianceReport
from ..utils.audit import AuditTrail
from .scout import ScoutAgent
from .wraith import WraithAgent
from .strategist import StrategistAgent
from .sentinel import SentinelAgent


class WorkflowState(TypedDict):
    """Shared state for the LangGraph workflow."""
    infrastructure: dict
    scout_findings: list[dict]
    scout_messages: list  # Raw AgentMessage objects for passing between nodes
    violations: list[dict]
    violation_objects: list  # Raw Violation objects
    risk_analysis: list[dict]
    remediation_scripts: list[dict]
    compliance_score: float
    confidence: float
    iteration: int
    escalated_violations: list[dict]
    current_agent: str
    error: str | None
    audit_trail: list[dict]
    phase_log: list[dict]
    deliberation_log: list  # Raw AgentMessage objects


def _serialize_violations(violations: list[Violation]) -> list[dict]:
    """Serialize Violation objects to dicts for LangGraph state."""
    return [
        {
            "id": v.id,
            "type": v.violation_type.value,
            "severity": v.severity.value,
            "description": v.description,
            "location": v.location,
            "detected_by": v.detected_by.value,
            "regulatory_reference": v.regulatory_reference,
            "risk_score": v.risk_score,
            "remediation_status": v.remediation_status.value,
            "remediation_action": v.remediation_action,
            "pii_count": len(v.pii_findings),
            "confidence": v.confidence,
            "escalation_target": v.escalation_target,
            "needs_verification": v.needs_verification,
        }
        for v in violations
    ]


def _serialize_messages(messages: list[AgentMessage]) -> list[dict]:
    """Serialize AgentMessage objects to dicts."""
    return [
        {
            "sender": m.sender.value,
            "content": m.content,
            "timestamp": m.timestamp.isoformat(),
            "metadata": m.metadata,
        }
        for m in messages
    ]


def _log_phase(state: WorkflowState, phase: str, message: str, data: dict = None):
    """Add a phase log entry to the state."""
    from datetime import datetime
    entry = {
        "phase": phase,
        "message": message,
        "timestamp": datetime.now().isoformat(),
        "data": data or {},
    }
    state.get("phase_log", []).append(entry)


def create_scout_node(chroma_collection=None):
    """Create the Scout agent node with error recovery."""
    def scout_node(state: WorkflowState) -> dict:
        try:
            scout = ScoutAgent(chroma_collection=chroma_collection)
            scout.build_knowledge_base()
            messages = scout.analyze_infrastructure(state["infrastructure"])

            audit_entries = state.get("audit_trail", [])
            audit = AuditTrail()
            audit.log("agent_complete", "Scout",
                      f"Regulatory analysis complete: {len(messages)} findings",
                      {"findings_count": len(messages)})
            audit_entries.extend(audit.to_list())

            return {
                "scout_findings": _serialize_messages(messages),
                "scout_messages": messages,
                "current_agent": "wraith",
                "audit_trail": audit_entries,
                "iteration": state.get("iteration", 0),
            }
        except Exception as e:
            return {
                "scout_findings": [],
                "scout_messages": [],
                "current_agent": "wraith",
                "error": f"Scout error: {str(e)}",
                "audit_trail": state.get("audit_trail", []) + [{
                    "event_type": "agent_error",
                    "agent": "Scout",
                    "action": f"Error: {str(e)}",
                    "details": {"traceback": traceback.format_exc()[:500]},
                }],
            }

    return scout_node


def create_wraith_node():
    """Create the Wraith agent node with error recovery."""
    def wraith_node(state: WorkflowState) -> dict:
        try:
            wraith = WraithAgent()
            violations = wraith.scan_infrastructure(state["infrastructure"])

            audit_entries = state.get("audit_trail", [])
            audit = AuditTrail()
            audit.log("agent_complete", "Wraith",
                      f"Scan complete: {len(violations)} violations detected",
                      {"violation_count": len(violations),
                       "critical": len([v for v in violations if v.severity == Severity.CRITICAL])})
            audit_entries.extend(audit.to_list())

            return {
                "violations": _serialize_violations(violations),
                "violation_objects": violations,
                "current_agent": "strategist",
                "audit_trail": audit_entries,
            }
        except Exception as e:
            return {
                "violations": [],
                "violation_objects": [],
                "current_agent": "strategist",
                "error": f"Wraith error: {str(e)}",
                "audit_trail": state.get("audit_trail", []) + [{
                    "event_type": "agent_error",
                    "agent": "Wraith",
                    "action": f"Error: {str(e)}",
                    "details": {},
                }],
            }

    return wraith_node


def create_strategist_node(llm_client=None):
    """Create the Strategist agent node with error recovery."""
    def strategist_node(state: WorkflowState) -> dict:
        try:
            strategist = StrategistAgent(llm_client=llm_client)
            violations = state.get("violation_objects", [])
            scout_messages = state.get("scout_messages", [])

            if not violations:
                return {
                    "confidence": 1.0,
                    "current_agent": "sentinel",
                    "risk_analysis": [],
                    "escalated_violations": [],
                    "deliberation_log": [],
                }

            analyzed, deliberation, confidence = strategist.analyze_violations(
                violations, scout_messages
            )

            audit_entries = state.get("audit_trail", [])
            audit = AuditTrail()
            audit.log("agent_complete", "Strategist",
                      f"Analysis complete. Confidence: {confidence:.2f}. "
                      f"Escalations: {len(strategist.escalated_violations)}",
                      {"confidence": confidence,
                       "escalation_count": len(strategist.escalated_violations)})
            audit_entries.extend(audit.to_list())

            return {
                "violations": _serialize_violations(analyzed),
                "violation_objects": analyzed,
                "risk_analysis": _serialize_messages(deliberation),
                "deliberation_log": deliberation,
                "confidence": confidence,
                "escalated_violations": strategist.escalated_violations,
                "current_agent": "pending_route",
                "audit_trail": audit_entries,
            }
        except Exception as e:
            return {
                "confidence": 0.5,
                "current_agent": "sentinel",
                "error": f"Strategist error: {str(e)}",
                "audit_trail": state.get("audit_trail", []) + [{
                    "event_type": "agent_error",
                    "agent": "Strategist",
                    "action": f"Error: {str(e)}",
                    "details": {},
                }],
            }

    return strategist_node


def create_escalation_node():
    """Create the escalation node for violations requiring human review."""
    def escalation_node(state: WorkflowState) -> dict:
        escalations = state.get("escalated_violations", [])

        audit_entries = state.get("audit_trail", [])
        audit = AuditTrail()
        for esc in escalations:
            audit.log("escalation", "Escalation",
                      f"Escalated {esc['violation_id']} to {esc['target']}",
                      esc)
        audit_entries.extend(audit.to_list())

        return {
            "current_agent": "sentinel",
            "audit_trail": audit_entries,
        }

    return escalation_node


def create_sentinel_node(llm_client=None):
    """Create the Sentinel agent node with error recovery."""
    def sentinel_node(state: WorkflowState) -> dict:
        try:
            sentinel = SentinelAgent(llm_client=llm_client)
            violations = state.get("violation_objects", [])

            if not violations:
                return {
                    "remediation_scripts": [],
                    "compliance_score": 100.0,
                    "current_agent": "complete",
                }

            scripts = sentinel.execute_remediation(violations)

            # Calculate compliance score
            severity_weights = {
                "critical": 15, "high": 8, "medium": 3, "low": 1, "info": 0,
            }
            total_deductions = sum(
                severity_weights.get(v.severity.value, 0) for v in violations
            )
            score = max(0.0, 100.0 - total_deductions)

            audit_entries = state.get("audit_trail", [])
            audit = AuditTrail()
            audit.log("agent_complete", "Sentinel",
                      f"Remediation complete. {len(scripts)} scripts generated. Score: {score:.1f}",
                      {"scripts_count": len(scripts), "score": score})
            audit_entries.extend(audit.to_list())

            # Append sentinel deliberation to existing log
            delib = state.get("deliberation_log", [])
            delib.extend(sentinel.execution_log)

            return {
                "remediation_scripts": scripts,
                "compliance_score": score,
                "current_agent": "complete",
                "audit_trail": audit_entries,
                "deliberation_log": delib,
            }
        except Exception as e:
            return {
                "remediation_scripts": [],
                "compliance_score": 0.0,
                "current_agent": "complete",
                "error": f"Sentinel error: {str(e)}",
                "audit_trail": state.get("audit_trail", []) + [{
                    "event_type": "agent_error",
                    "agent": "Sentinel",
                    "action": f"Error: {str(e)}",
                    "details": {},
                }],
            }

    return sentinel_node


def _route_after_strategist(state: WorkflowState) -> str:
    """Conditional routing after Strategist based on confidence and escalations.

    Graph structure:
      scout -> wraith -> strategist --[high confidence]--> sentinel -> END
                              |   ^                          ^
                              |   +-- feedback_scout --------+
                              |      (deep regulatory lookup, skip wraith)
                              +--[has escalated]--> escalation -> sentinel
    """
    confidence = state.get("confidence", 0.5)
    iteration = state.get("iteration", 0)
    escalated = state.get("escalated_violations", [])

    # Priority 1: Escalated violations need immediate routing (don't delay)
    if escalated:
        return "escalation"

    # Priority 2: Low confidence → feedback loop for deeper analysis
    if confidence < 0.7 and iteration < 2:
        return "feedback_scout"

    # Normal path: high confidence, no escalations → sentinel
    return "sentinel"


def build_workflow(chroma_collection=None, llm_client=None) -> "StateGraph":
    """Build the LangGraph workflow with conditional edges and feedback loops."""
    if not LANGGRAPH_AVAILABLE:
        raise ImportError("langgraph is required. Install with: pip install langgraph")

    workflow = StateGraph(WorkflowState)

    # Add agent nodes
    workflow.add_node("scout", create_scout_node(chroma_collection))
    workflow.add_node("wraith", create_wraith_node())
    workflow.add_node("strategist", create_strategist_node(llm_client))
    workflow.add_node("escalation", create_escalation_node())
    workflow.add_node("sentinel", create_sentinel_node(llm_client=llm_client))

    # Feedback loop: deep analysis on existing violations (NOT re-running same scan)
    def feedback_scout_node(state: WorkflowState) -> dict:
        """Deep-analyze existing violations for enriched regulatory context.

        Unlike the initial scout pass which broadly scans infrastructure,
        this targets low-confidence violations specifically with deeper
        regulatory lookups, boosting their confidence scores.
        """
        iteration = state.get("iteration", 0) + 1
        scout = ScoutAgent(chroma_collection=chroma_collection)
        scout.build_knowledge_base()

        # Use deep_analyze_violations which targets low-confidence violations
        violations = state.get("violation_objects", [])
        messages = scout.deep_analyze_violations(violations, state["infrastructure"])

        audit_entries = state.get("audit_trail", [])
        audit = AuditTrail()
        low_conf_count = len([v for v in violations if v.confidence < 0.8])
        audit.log("feedback_loop", "Scout",
                  f"Deep analysis iteration {iteration}: enriched {low_conf_count} "
                  f"low-confidence violations with targeted regulatory context",
                  {"iteration": iteration, "low_confidence_violations": low_conf_count})
        audit_entries.extend(audit.to_list())

        existing_findings = state.get("scout_findings", [])
        new_findings = _serialize_messages(messages)

        return {
            "scout_findings": existing_findings + new_findings,
            "scout_messages": state.get("scout_messages", []) + messages,
            # violation_objects have been mutated by deep_analyze (confidence boosted)
            "violation_objects": violations,
            "violations": _serialize_violations(violations),
            "current_agent": "strategist",
            "iteration": iteration,
            "audit_trail": audit_entries,
        }

    workflow.add_node("feedback_scout", feedback_scout_node)

    # Define edges
    workflow.set_entry_point("scout")
    workflow.add_edge("scout", "wraith")
    workflow.add_edge("wraith", "strategist")

    # Conditional edge after Strategist
    workflow.add_conditional_edges(
        "strategist",
        _route_after_strategist,
        {
            "sentinel": "sentinel",
            "feedback_scout": "feedback_scout",
            "escalation": "escalation",
        },
    )

    # Feedback goes directly to strategist (skip wraith — infra hasn't changed,
    # violations already exist, only regulatory context was enriched)
    workflow.add_edge("feedback_scout", "strategist")

    # Escalation → Sentinel
    workflow.add_edge("escalation", "sentinel")

    # Sentinel → END
    workflow.add_edge("sentinel", END)

    return workflow.compile()


def run_workflow(
    infrastructure: dict,
    chroma_collection=None,
    llm_client=None,
    progress_callback=None,
) -> dict:
    """Run the full agent council workflow and return results."""
    graph = build_workflow(chroma_collection, llm_client)

    initial_state: WorkflowState = {
        "infrastructure": infrastructure,
        "scout_findings": [],
        "scout_messages": [],
        "violations": [],
        "violation_objects": [],
        "risk_analysis": [],
        "remediation_scripts": [],
        "compliance_score": 0.0,
        "confidence": 0.0,
        "iteration": 0,
        "escalated_violations": [],
        "current_agent": "scout",
        "error": None,
        "audit_trail": [],
        "phase_log": [],
        "deliberation_log": [],
    }

    # Use invoke for complete state propagation
    result = graph.invoke(initial_state)

    if progress_callback:
        progress_callback({
            "phase": "complete",
            "message": "LangGraph workflow complete",
            "current_agent": "complete",
        })

    return result
