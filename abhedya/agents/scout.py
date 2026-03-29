"""Agent A: The Scout - Legal Intelligence Agent.

Maintains continuous awareness of the regulatory landscape.
Translates legal requirements into technical specifications using RAG.
"""

from __future__ import annotations
import os
import json
from pathlib import Path
from typing import Optional

from ..utils.models import (
    AgentMessage, AgentRole, RegulatoryRequirement, ViolationType
)


class ScoutAgent:
    """Legal Intelligence Agent using RAG over regulatory documents."""

    def __init__(self, chroma_collection=None):
        self.role = AgentRole.SCOUT
        self.collection = chroma_collection
        self.regulations_dir = Path(__file__).parent.parent / "data" / "regulations"
        self._regulation_cache: dict[str, str] = {}
        self._load_regulations()

    def _load_regulations(self):
        """Load regulation text files into memory."""
        if self.regulations_dir.exists():
            for f in self.regulations_dir.glob("*.txt"):
                self._regulation_cache[f.stem] = f.read_text(encoding="utf-8")

    def build_knowledge_base(self):
        """Index regulations into ChromaDB for RAG retrieval."""
        if self.collection is None:
            return

        documents = []
        metadatas = []
        ids = []

        for name, text in self._regulation_cache.items():
            # Split into chunks of ~500 chars with overlap
            chunks = self._chunk_text(text, chunk_size=500, overlap=50)
            for i, chunk in enumerate(chunks):
                doc_id = f"{name}_chunk_{i}"
                documents.append(chunk)
                metadatas.append({"source": name, "chunk_index": i})
                ids.append(doc_id)

        if documents:
            # Upsert to avoid duplicates
            self.collection.upsert(
                documents=documents,
                metadatas=metadatas,
                ids=ids,
            )

    def _chunk_text(self, text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
        """Split text into overlapping chunks."""
        chunks = []
        start = 0
        while start < len(text):
            end = start + chunk_size
            chunk = text[start:end]
            if chunk.strip():
                chunks.append(chunk.strip())
            start = end - overlap
        return chunks

    def query_regulation(self, query: str, n_results: int = 5) -> list[dict]:
        """Query the regulatory knowledge base."""
        if self.collection is None:
            return self._fallback_search(query)

        try:
            results = self.collection.query(
                query_texts=[query],
                n_results=n_results,
            )
            return [
                {
                    "text": doc,
                    "source": meta.get("source", "unknown"),
                    "relevance": 1 - dist if dist else 0.5,
                }
                for doc, meta, dist in zip(
                    results["documents"][0],
                    results["metadatas"][0],
                    results.get("distances", [[]])[0] or [None] * n_results,
                )
            ]
        except Exception:
            return self._fallback_search(query)

    def _fallback_search(self, query: str) -> list[dict]:
        """Simple keyword search when ChromaDB is unavailable."""
        results = []
        query_lower = query.lower()
        keywords = query_lower.split()

        for name, text in self._regulation_cache.items():
            text_lower = text.lower()
            score = sum(1 for kw in keywords if kw in text_lower) / max(len(keywords), 1)
            if score > 0:
                # Find the most relevant section
                best_section = ""
                best_score = 0
                sections = text.split("\n\n")
                for section in sections:
                    s_score = sum(1 for kw in keywords if kw in section.lower())
                    if s_score > best_score:
                        best_score = s_score
                        best_section = section

                results.append({
                    "text": best_section[:500] if best_section else text[:500],
                    "source": name,
                    "relevance": score,
                })

        results.sort(key=lambda x: x["relevance"], reverse=True)
        return results[:5]

    def translate_to_technical(self, violation_type: ViolationType) -> RegulatoryRequirement:
        """Translate a violation type into specific technical requirements."""
        mappings = {
            ViolationType.PII_EXPOSURE: RegulatoryRequirement(
                regulation="DPDP Act 2023",
                section="Section 8(2)",
                requirement_text="Data Fiduciary shall build reasonable security safeguards to prevent personal data breach.",
                technical_controls=[
                    "Encrypt all PII fields at rest using AES-256",
                    "Mask PII in API responses (show only last 4 digits)",
                    "Implement field-level access control",
                    "Enable PII detection in log streams",
                    "Deploy data masking in non-production environments",
                ],
                penalty_info="Up to ₹250 crore per breach incident",
            ),
            ViolationType.CONSENT_MISSING: RegulatoryRequirement(
                regulation="DPDP Act 2023",
                section="Section 4 & 6",
                requirement_text="Personal data processing requires free, specific, informed consent with clear affirmative action.",
                technical_controls=[
                    "Implement consent management platform",
                    "Record consent timestamp, scope, and purpose",
                    "Provide consent withdrawal mechanism",
                    "Audit all records for valid consent status",
                    "Block processing for records without valid consent",
                ],
                penalty_info="Up to ₹200 crore for processing without consent",
            ),
            ViolationType.DATA_RETENTION: RegulatoryRequirement(
                regulation="DPDP Act 2023",
                section="Section 8(4)",
                requirement_text="Data Fiduciary shall erase personal data when purpose is met or consent is withdrawn.",
                technical_controls=[
                    "Implement automated data lifecycle management",
                    "Define retention periods per data category",
                    "Schedule automated purge jobs",
                    "Maintain deletion audit trail",
                    "Handle cascading deletions across linked tables",
                ],
                penalty_info="Up to ₹200 crore for retention violations",
            ),
            ViolationType.ACCESS_CONTROL: RegulatoryRequirement(
                regulation="RBI IT Governance Guidelines",
                section="Access Control Framework",
                requirement_text="Banks must implement MFA, PAM, quarterly access reviews, and segregation of duties.",
                technical_controls=[
                    "Enable MFA for all critical system access",
                    "Implement privileged access management (PAM)",
                    "Conduct quarterly access certification reviews",
                    "Enforce automatic session timeout (5 min)",
                    "Apply principle of least privilege",
                    "Revoke unused service account permissions",
                ],
                penalty_info="₹2 crore + regulatory restrictions per violation",
            ),
            ViolationType.SHADOW_AI: RegulatoryRequirement(
                regulation="DPDP Act 2023 + RBI Guidelines",
                section="Section 8 + Data Classification",
                requirement_text="Unauthorized data flows to external AI tools constitute data breach.",
                technical_controls=[
                    "Deploy DLP rules to detect AI tool usage",
                    "Block unauthorized API calls to external LLM providers",
                    "Implement approved AI tool whitelist",
                    "Monitor clipboard and paste operations for PII",
                    "Train employees on data handling policies",
                ],
                penalty_info="Up to ₹250 crore if PII is leaked to external AI",
            ),
            ViolationType.ENCRYPTION_GAP: RegulatoryRequirement(
                regulation="DPDP Act 2023",
                section="Section 8(2)",
                requirement_text="Reasonable security safeguards including encryption for personal data.",
                technical_controls=[
                    "Encrypt all personal data at rest (AES-256)",
                    "Enforce TLS 1.3 for data in transit",
                    "Implement key management system (KMS)",
                    "Rotate encryption keys annually",
                    "Audit encryption coverage quarterly",
                ],
                penalty_info="Up to ₹250 crore for breach due to inadequate safeguards",
            ),
            ViolationType.AUDIT_TRAIL: RegulatoryRequirement(
                regulation="RBI Guidelines",
                section="Audit Trail Framework",
                requirement_text="Complete audit trails for all financial transactions, minimum 5-year retention.",
                technical_controls=[
                    "Enable comprehensive audit logging",
                    "Implement tamper-evident log storage",
                    "Set log retention to 5+ years",
                    "Deploy real-time log monitoring",
                    "Alert on audit log gaps or tampering",
                ],
                penalty_info="₹5 crore per violation + mandatory third-party audit",
            ),
            ViolationType.CROSS_BORDER: RegulatoryRequirement(
                regulation="RBI Data Localization + DPDP Act",
                section="RBI Circular + Section 16",
                requirement_text="Payment data must be stored only in India. Cross-border transfers require approval.",
                technical_controls=[
                    "Audit all data storage locations",
                    "Disable cross-region replication to non-India regions",
                    "Implement geo-fencing for data storage",
                    "Review CDN caching policies for PII",
                    "Document all cross-border data flows",
                ],
                penalty_info="₹5 crore per violation + potential license revocation",
            ),
            ViolationType.DATA_MINIMIZATION: RegulatoryRequirement(
                regulation="DPDP Act 2023",
                section="Section 4(3)",
                requirement_text="Consent limited to personal data necessary for specified purpose.",
                technical_controls=[
                    "Audit API responses for unnecessary PII fields",
                    "Implement field-level response filtering",
                    "Review data collection forms for minimal fields",
                    "Remove PII from analytics pipelines",
                    "Apply purpose-specific data views",
                ],
                penalty_info="Up to ₹200 crore",
            ),
            ViolationType.PURPOSE_LIMITATION: RegulatoryRequirement(
                regulation="DPDP Act 2023",
                section="Section 4(1)",
                requirement_text="Data processed only for lawful purpose for which consent was given.",
                technical_controls=[
                    "Tag all data with collection purpose",
                    "Enforce purpose-based access policies",
                    "Block cross-purpose data sharing",
                    "Audit ML training data for purpose compliance",
                    "Implement data lineage tracking",
                ],
                penalty_info="Up to ₹200 crore",
            ),
        }

        return mappings.get(
            violation_type,
            RegulatoryRequirement(
                regulation="General Compliance",
                section="N/A",
                requirement_text="Review applicable regulations.",
                technical_controls=["Conduct manual compliance review"],
            ),
        )

    def analyze_infrastructure(self, infra_data: dict) -> list[AgentMessage]:
        """Analyze infrastructure against regulatory requirements."""
        messages = []

        # Check for data localization issues
        if "assets" in infra_data:
            for asset in infra_data["assets"]:
                backup = asset.get("backup", {})
                if backup.get("cross_region_replication"):
                    messages.append(AgentMessage(
                        sender=self.role,
                        content=f"🔴 CRITICAL: Asset '{asset['name']}' has cross-region replication "
                                f"to non-India region. This violates RBI Data Localization requirements. "
                                f"Penalty: Up to ₹5 crore per violation + license risk.",
                        metadata={"severity": "critical", "regulation": "RBI Data Localization"},
                    ))

        # Check network for data localization
        network = infra_data.get("network", {})
        if "global" in str(network.get("cdn", "")).lower():
            messages.append(AgentMessage(
                sender=self.role,
                content="⚠️ HIGH: CDN with global edge locations may cache PII outside India. "
                        "Review caching policies to ensure compliance with data localization.",
                metadata={"severity": "high", "regulation": "RBI Data Localization"},
            ))

        if not messages:
            messages.append(AgentMessage(
                sender=self.role,
                content="Scout analysis complete. Regulatory requirements mapped to infrastructure.",
                metadata={"severity": "info"},
            ))

        return messages

    def deep_analyze_violations(self, violations: list, infra_data: dict) -> list[AgentMessage]:
        """Do targeted regulatory lookup on existing violations, focusing on low-confidence ones.

        Unlike analyze_infrastructure() which scans infra broadly, this method takes
        existing violations and enriches them with deeper regulatory context,
        especially for violations with low confidence scores.

        Args:
            violations: list of Violation objects from Wraith
            infra_data: infrastructure dict for additional context

        Returns:
            list of AgentMessage with enriched regulatory context per violation
        """
        messages = []

        # Sort violations by confidence ascending so low-confidence ones get attention first
        sorted_violations = sorted(violations, key=lambda v: v.confidence)

        for v in sorted_violations:
            # Focus deeper analysis on low-confidence violations (< 0.8)
            is_low_confidence = v.confidence < 0.8

            # Build a targeted query from the violation details
            query = f"{v.violation_type.value} {v.description[:100]} {v.location}"
            reg_results = self.query_regulation(query)

            # Also get the technical requirement mapping
            req = self.translate_to_technical(v.violation_type)

            if is_low_confidence:
                # Deep dive: more regulatory references, enriched context
                reg_context = "\n".join(
                    f"  - [{r['source']}] (relevance: {r['relevance']:.2f}): {r['text'][:200]}"
                    for r in reg_results[:3]
                )
                messages.append(AgentMessage(
                    sender=self.role,
                    content=(
                        f"DEEP ANALYSIS (low confidence {v.confidence:.2f}): "
                        f"Violation {v.id} - {v.violation_type.value} at {v.location}\n"
                        f"Applicable regulation: {req.regulation} {req.section}\n"
                        f"Requirement: {req.requirement_text}\n"
                        f"Penalty exposure: {req.penalty_info}\n"
                        f"Technical controls needed: {', '.join(req.technical_controls[:3])}\n"
                        f"Supporting regulatory references:\n{reg_context}"
                    ),
                    metadata={
                        "severity": v.severity.value,
                        "regulation": req.regulation,
                        "violation_id": v.id,
                        "original_confidence": v.confidence,
                        "deep_analysis": True,
                    },
                ))

                # Enrich the violation with additional regulatory reference
                if reg_results:
                    best = reg_results[0]
                    v.regulatory_reference = (
                        f"{req.regulation} {req.section} - {req.requirement_text[:100]}. "
                        f"Source: [{best['source']}]"
                    )
                # Boost confidence slightly since we've done deeper lookup
                v.confidence = min(1.0, v.confidence + 0.10)
                if v.needs_verification:
                    v.needs_verification = False
            else:
                # High confidence: lighter enrichment pass
                messages.append(AgentMessage(
                    sender=self.role,
                    content=(
                        f"Confirmed: Violation {v.id} - {v.violation_type.value} at {v.location}. "
                        f"Regulation: {req.regulation} {req.section}. "
                        f"Penalty: {req.penalty_info}. Confidence: {v.confidence:.2f}."
                    ),
                    metadata={
                        "severity": v.severity.value,
                        "regulation": req.regulation,
                        "violation_id": v.id,
                        "original_confidence": v.confidence,
                        "deep_analysis": False,
                    },
                ))

        if not messages:
            messages.append(AgentMessage(
                sender=self.role,
                content="Deep analysis complete. No violations to enrich.",
                metadata={"severity": "info"},
            ))

        return messages

    def get_regulatory_context(self, query: str) -> str:
        """Get regulatory context for a given query - used by other agents."""
        results = self.query_regulation(query)
        if not results:
            return "No specific regulatory guidance found."

        context_parts = []
        for r in results[:3]:
            context_parts.append(f"[{r['source']}] {r['text']}")

        return "\n\n".join(context_parts)
