"""
ABHEDYA - FastAPI Backend for Sovereign Multi-Agent Compliance System.

Exposes REST endpoints wrapping the existing agent pipeline:
- POST /api/scan        - Run full compliance scan
- GET  /api/health      - Health check
- POST /api/pii/scan    - Scan text for PII patterns
- POST /api/regulatory/search - Search regulatory knowledge base
- GET  /api/infrastructure    - Get loaded infrastructure data
- GET  /api/audit       - Get tamper-evident audit trail
"""

import sys
import os
import json
import traceback
from datetime import datetime
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

# Load .env file for API keys
from dotenv import load_dotenv
load_dotenv(Path(__file__).parent / ".env")

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional

from abhedya.agents.orchestrator import AbhedyaOrchestrator
from abhedya.agents.scout import ScoutAgent
from abhedya.agents.wraith import WraithAgent
from abhedya.utils.llm_client import LLMClient


# --- Pydantic Request / Response Models ---

class ScanRequest(BaseModel):
    infra_path: Optional[str] = Field(
        None,
        description="Path to a custom infrastructure JSON file. "
                    "If omitted, the default sample infrastructure is used.",
    )
    infra_data: Optional[dict] = Field(
        None,
        description="Inline infrastructure data dict. Takes precedence over infra_path.",
    )


class PIIScanRequest(BaseModel):
    text: str = Field(..., description="Text to scan for PII patterns.")


class RegulatorySearchRequest(BaseModel):
    query: str = Field(..., description="Free-text query against the regulatory knowledge base.")
    n_results: int = Field(5, ge=1, le=20, description="Maximum number of results to return.")


# --- Helper: convert dataclass / enum objects to JSON-safe dicts ---

def _violation_to_dict(v) -> dict:
    """Serialise a single Violation dataclass to a plain dict."""
    return {
        "id": v.id,
        "violation_type": v.violation_type.value if hasattr(v.violation_type, "value") else str(v.violation_type),
        "severity": v.severity.value if hasattr(v.severity, "value") else str(v.severity),
        "description": v.description,
        "location": v.location,
        "detected_by": v.detected_by.value if hasattr(v.detected_by, "value") else str(v.detected_by),
        "detected_at": v.detected_at.isoformat() if isinstance(v.detected_at, datetime) else str(v.detected_at),
        "regulatory_reference": v.regulatory_reference,
        "risk_score": v.risk_score,
        "remediation_status": v.remediation_status.value if hasattr(v.remediation_status, "value") else str(v.remediation_status),
        "remediation_action": v.remediation_action,
        "pii_findings_count": len(v.pii_findings) if v.pii_findings else 0,
        "confidence": getattr(v, "confidence", 0.0),
        "escalation_target": getattr(v, "escalation_target", ""),
        "needs_verification": getattr(v, "needs_verification", False),
    }


def _agent_message_to_dict(msg) -> dict:
    """Serialise an AgentMessage dataclass to a plain dict."""
    return {
        "sender": msg.sender.value if hasattr(msg.sender, "value") else str(msg.sender),
        "content": msg.content,
        "timestamp": msg.timestamp.isoformat() if isinstance(msg.timestamp, datetime) else str(msg.timestamp),
        "metadata": msg.metadata if isinstance(msg.metadata, dict) else {},
    }


def _pii_finding_to_dict(f) -> dict:
    """Serialise a PIIFinding dataclass to a plain dict."""
    return {
        "pii_type": f.pii_type,
        "context": f.context,
        "location": f.location,
        "is_protected": f.is_protected,
        "encryption_status": getattr(f, "encryption_status", "unknown"),
    }


# --- Application Factory ---

def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""

    app = FastAPI(
        title="ABHEDYA Compliance API",
        description=(
            "REST API for the ABHEDYA Sovereign Multi-Agent Ecosystem "
            "for Autonomous Compliance & Cyber-Remediation."
        ),
        version="1.0.0",
    )

    # CORS middleware - allow all origins for development
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Initialize LLM client (auto-detects available backend)
    llm_client = LLMClient(provider="auto")

    # Shared state: keep the most recent orchestrator so /api/infrastructure
    # and /api/audit can return data from the last scan.
    _state: dict = {
        "orchestrator": None,
        "infrastructure": None,
    }

    # --- Endpoints ---

    @app.get("/api/health")
    def health_check():
        """Basic health / readiness probe."""
        return {
            "status": "healthy",
            "service": "abhedya-compliance-api",
            "timestamp": datetime.now().isoformat(),
            "llm_status": llm_client.model_info,
        }

    @app.post("/api/scan")
    def run_full_scan(req: ScanRequest = ScanRequest()):
        """
        Execute the full 4-agent compliance scan pipeline.

        Returns the complete compliance report including score,
        violations, recommendations, remediation scripts, risk
        summary, agent deliberations, and phase log.
        """
        try:
            # Optional ChromaDB integration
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

            # Pass LLM client to orchestrator
            orchestrator = AbhedyaOrchestrator(
                chroma_collection=chroma_collection,
                llm_client=llm_client if llm_client.is_available else None,
            )

            # Load infrastructure with validation
            if req.infra_data:
                if not isinstance(req.infra_data, dict):
                    raise HTTPException(
                        status_code=400,
                        detail="infra_data must be a JSON object with 'assets' array.",
                    )
                orchestrator.load_infrastructure(infra_data=req.infra_data)
            elif req.infra_path:
                orchestrator.load_infrastructure(infra_path=req.infra_path)
            else:
                orchestrator.load_infrastructure()

            infra = orchestrator.get_state().get("infrastructure", {})
            if not infra or not infra.get("assets"):
                raise HTTPException(
                    status_code=400,
                    detail="Infrastructure data is empty or missing 'assets'. "
                           "Provide valid infrastructure JSON or use the default sample.",
                )

            # Persist for later queries
            _state["orchestrator"] = orchestrator
            _state["infrastructure"] = orchestrator.get_state()["infrastructure"]

            # Run the full scan
            report = orchestrator.run_full_scan()

            # Collect remediation scripts from orchestrator state
            remediation_scripts = orchestrator.get_state().get("remediation_scripts", [])

            return {
                "compliance_score": report.overall_score,
                "violations": [_violation_to_dict(v) for v in report.violations],
                "recommendations": report.recommendations,
                "remediation_scripts": remediation_scripts,
                "risk_summary": report.risk_summary,
                "agent_deliberations": [
                    _agent_message_to_dict(m) for m in report.agent_deliberations
                ],
                "phase_log": orchestrator.get_phase_log(),
            }

        except Exception as exc:
            traceback.print_exc()
            raise HTTPException(
                status_code=500,
                detail=f"Scan failed: {str(exc)}",
            )

    @app.post("/api/pii/scan")
    def scan_pii(req: PIIScanRequest):
        """
        Scan arbitrary text for Indian PII patterns
        (Aadhaar, PAN, Phone, Email, IFSC, Credit Card, Passport, GST).
        """
        try:
            import re
            wraith = WraithAgent()
            findings = wraith.scan_text_for_pii(req.text)

            # Generate masked text
            masked = req.text
            for pii_type, config in wraith.pii_patterns.items():
                masked = re.sub(config["pattern"], f"[{pii_type.upper()}_REDACTED]", masked)

            return {
                "findings": [_pii_finding_to_dict(f) for f in findings],
                "masked_text": masked,
                "count": len(findings),
            }
        except Exception as exc:
            traceback.print_exc()
            raise HTTPException(
                status_code=500,
                detail=f"PII scan failed: {str(exc)}",
            )

    @app.post("/api/regulatory/search")
    def search_regulatory(req: RegulatorySearchRequest):
        """
        Search the regulatory knowledge base using keyword / RAG lookup.
        """
        try:
            scout = ScoutAgent()
            results = scout.query_regulation(req.query, n_results=req.n_results)
            return {
                "results": results,
                "count": len(results),
            }
        except Exception as exc:
            traceback.print_exc()
            raise HTTPException(
                status_code=500,
                detail=f"Regulatory search failed: {str(exc)}",
            )

    @app.get("/api/infrastructure")
    def get_infrastructure():
        """
        Return the infrastructure data that was loaded during the most
        recent scan.  Returns 404 if no scan has been executed yet.
        """
        infra = _state.get("infrastructure")
        if not infra:
            default_path = (
                Path(__file__).parent / "data" / "sample_infra" / "infrastructure.json"
            )
            if default_path.exists():
                with open(default_path, "r", encoding="utf-8") as f:
                    infra = json.load(f)
                _state["infrastructure"] = infra

        if not infra:
            raise HTTPException(
                status_code=404,
                detail="No infrastructure data loaded. Run a scan first or provide infrastructure data.",
            )

        return {"infrastructure": infra}

    @app.get("/api/audit")
    def get_audit_trail():
        """
        Return the tamper-evident audit trail from the most recent scan,
        including SHA-256 chain integrity verification.
        """
        orchestrator = _state.get("orchestrator")
        if not orchestrator or not hasattr(orchestrator, "audit"):
            raise HTTPException(
                status_code=404,
                detail="No audit trail available. Run a scan first.",
            )

        audit = orchestrator.audit
        integrity = audit.verify_integrity()

        return {
            "entries": audit.to_list(),
            "integrity": integrity,
            "correlation_id": audit.correlation_id,
            "total_entries": len(audit.entries),
        }

    return app


# --- Module-level app instance (for uvicorn discovery) ---
app = create_app()
