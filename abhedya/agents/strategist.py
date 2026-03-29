"""Agent C: The Strategist - Reasoning Engine.

Synthesizes inputs from Scout and Wraith through advanced reasoning.
Performs risk calculus, resolves conflicting constraints, and integrates
LLM-enhanced analysis when available. Implements confidence-based
escalation logic per Track 5 requirements.
"""

from __future__ import annotations
import json
import os
import re
from datetime import datetime

from ..utils.models import (
    AgentMessage, AgentRole, RemediationStatus, Severity, Violation, ViolationType
)


class StrategistAgent:
    """Reasoning engine that analyzes violations and determines remediation strategy."""

    def __init__(self, llm_client=None):
        self.role = AgentRole.STRATEGIST
        self.llm = llm_client
        self.deliberation_log: list[AgentMessage] = []
        self.escalated_violations: list[dict] = []

    def analyze_violations(
        self,
        violations: list[Violation],
        scout_context: list[AgentMessage],
    ) -> tuple[list[Violation], list[AgentMessage], float]:
        """
        Analyze violations with regulatory context and produce prioritized
        remediation plan.

        Returns: (violations, deliberation_log, confidence)
        """
        self.deliberation_log = []
        self.escalated_violations = []
        self._llm_findings_count = 0
        self._scout_context = scout_context  # Store for use in sub-methods

        # Guard: refuse to analyze empty violations
        if not violations:
            self._log(
                "REFUSAL: No violations detected by Wraith. "
                "Either the infrastructure is fully compliant (unlikely) or "
                "the scan scope was insufficient. Recommending manual audit.",
                {"refusal": True, "reason": "no_violations"},
            )
            return violations, self.deliberation_log, 1.0

        # Step 1: Risk scoring and prioritization
        self._log("Beginning risk analysis of {} detected violations.".format(len(violations)))
        prioritized = self._prioritize_violations(violations)

        # Step 2: Conflict resolution (includes domain edge cases)
        self._log("Checking for conflicting remediation constraints...")
        resolved = self._resolve_conflicts(prioritized)

        # Step 3: Escalation checks (Track 5 requirement)
        self._log("Evaluating confidence thresholds and escalation triggers...")
        self._check_escalation(resolved)

        if self.escalated_violations:
            targets = set(e["target"] for e in self.escalated_violations)
            self._log(
                f"ESCALATION SUMMARY: {len(self.escalated_violations)} violation(s) "
                f"REFUSED for auto-remediation — escalated to {', '.join(targets)}. "
                f"These require human decision before any automated action proceeds.",
                {"escalation_summary": True, "count": len(self.escalated_violations)},
            )

        # Step 4: Determine remediation strategies
        self._log("Generating remediation strategies for each violation...")
        strategized = self._determine_remediation(resolved)

        # Step 5: Compute confidence from actual violation data
        data_confidence = self._compute_overall_confidence(strategized)

        # Step 6: LLM can boost confidence if available
        llm_confidence = self._llm_enhanced_analysis(strategized, scout_context)

        # Step 6b: Re-prioritize any LLM-added violations (they need risk_score)
        self._prioritize_violations(strategized)

        # Overall = max of data-driven and LLM-enhanced confidence
        overall_confidence = max(data_confidence, llm_confidence)
        self._log(
            f"Overall analysis confidence: {overall_confidence:.2f} "
            f"(data-driven: {data_confidence:.2f}, LLM: {llm_confidence:.2f})",
            {"confidence": overall_confidence, "data_confidence": data_confidence},
        )

        # Step 7: Generate executive summary
        self._generate_executive_summary(strategized)

        return strategized, self.deliberation_log, overall_confidence

    @staticmethod
    def _parse_llm_json(text: str):
        """Robustly parse JSON from LLM output, handling common issues."""
        # Strip markdown code fences
        text = text.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[-1]
        if text.endswith("```"):
            text = text.rsplit("```", 1)[0]
        text = text.strip()

        # Find JSON boundaries
        # For objects
        obj_start = text.find("{")
        obj_end = text.rfind("}")
        # For arrays
        arr_start = text.find("[")
        arr_end = text.rfind("]")

        # Prefer the outermost structure (array wrapping object, or vice versa)
        candidates = []
        if arr_start != -1 and arr_end > arr_start and (
            obj_start == -1 or arr_start <= obj_start
        ):
            candidates.append(text[arr_start:arr_end + 1])
        if obj_start != -1 and obj_end > obj_start:
            candidates.append(text[obj_start:obj_end + 1])

        for candidate in candidates:
            # Try direct parse first
            try:
                return json.loads(candidate)
            except json.JSONDecodeError:
                pass

            # Fix common LLM JSON issues
            fixed = candidate
            # Fix unquoted property names: { key: "value" } -> { "key": "value" }
            fixed = re.sub(
                r'(?<=[\{,\n])\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*:',
                r' "\1":',
                fixed,
            )
            # Fix trailing commas before } or ]
            fixed = re.sub(r',\s*([}\]])', r'\1', fixed)
            # Fix single quotes to double quotes (but not inside strings)
            fixed = fixed.replace("'", '"')

            try:
                return json.loads(fixed)
            except json.JSONDecodeError:
                continue

        raise ValueError(f"Could not parse JSON from LLM response (len={len(text)})")

    def _log(self, message: str, metadata: dict = None):
        """Log a deliberation message."""
        self.deliberation_log.append(AgentMessage(
            sender=self.role,
            content=message,
            metadata=metadata or {},
        ))

    def _prioritize_violations(self, violations: list[Violation]) -> list[Violation]:
        """Assign risk scores and prioritize violations."""
        for v in violations:
            # Composite risk score based on severity, type, and context
            base_score = {
                Severity.CRITICAL: 9.0,
                Severity.HIGH: 7.0,
                Severity.MEDIUM: 5.0,
                Severity.LOW: 3.0,
                Severity.INFO: 1.0,
            }.get(v.severity, 5.0)

            # Regulatory penalty multiplier
            penalty_multiplier = {
                ViolationType.PII_EXPOSURE: 1.1,
                ViolationType.CONSENT_MISSING: 1.15,
                ViolationType.CROSS_BORDER: 1.2,
                ViolationType.SHADOW_AI: 1.1,
                ViolationType.ENCRYPTION_GAP: 1.05,
                ViolationType.DATA_RETENTION: 0.95,
                ViolationType.ACCESS_CONTROL: 0.9,
                ViolationType.AUDIT_TRAIL: 0.85,
            }.get(v.violation_type, 1.0)

            # PII volume multiplier
            pii_multiplier = 1.0 + (len(v.pii_findings) * 0.05)

            v.risk_score = min(10.0, base_score * penalty_multiplier * pii_multiplier)

        # Sort by risk score descending
        violations.sort(key=lambda v: v.risk_score, reverse=True)

        self._log(
            f"Risk prioritization complete. Top risk: {violations[0].violation_type.value} "
            f"(score: {violations[0].risk_score:.1f}) at {violations[0].location}"
            if violations else "No violations to prioritize."
        )

        return violations

    def _resolve_conflicts(self, violations: list[Violation]) -> list[Violation]:
        """Resolve conflicting remediation requirements including domain edge cases."""
        retention_violations = [v for v in violations if v.violation_type == ViolationType.DATA_RETENTION]
        consent_violations = [v for v in violations if v.violation_type == ViolationType.CONSENT_MISSING]

        # --- Edge Case 1: Consent retroactivity for legacy data ---
        if consent_violations:
            _legacy_keywords = [
                "legacy", "old", "pre-", "migrated", "historical", "archive",
                "previous system", "inherited", "backfill",
            ]
            _legacy_years = [str(y) for y in range(2010, 2024)]  # 2010-2023
            legacy_found = any(
                any(kw in v.description.lower() for kw in _legacy_keywords)
                or any(yr in v.description for yr in _legacy_years)
                for v in consent_violations
            )
            if legacy_found:
                self._log(
                    "⚡ EDGE CASE: Legacy data consent retroactivity detected. "
                    "DPDP Act (2023) does not apply retroactively to data collection, "
                    "but ongoing processing of pre-2023 records requires valid consent. "
                    "RESOLUTION: Differentiate treatment — anonymize pre-2023 records "
                    "where re-consent is impractical; initiate re-consent campaign for "
                    "post-2023 records. This preserves operational data while achieving "
                    "compliance.",
                    {"edge_case": "consent_retroactivity", "regulation": "DPDP Act 2023"},
                )
                # ACTUALLY modify consent violations for legacy/pre-2023 data
                for v in consent_violations:
                    # Guard against re-applying on feedback loop iterations
                    if "[LEGACY DATA" not in v.description:
                        v.description = (
                            f"[LEGACY DATA - RETROACTIVITY APPLIES] {v.description} "
                            f"Note: DPDP Act 2023 is not retroactive to original collection; "
                            f"differentiated treatment required for pre-2023 vs post-2023 records."
                        )
                    v.remediation_action = (
                        "DIFFERENTIATED CONSENT REMEDIATION (Legacy Data Detected):\n"
                        "For pre-2023 records: anonymize immediately (DPDP not retroactive to collection). "
                        "For post-2023: re-consent campaign.\n\n"
                        "Steps:\n"
                        "1. Identify records by collection date (pre/post 2023-08-11)\n"
                        "2. Pre-2023 records: anonymize PII fields in-place, retain operational data\n"
                        "3. Post-2023 records: launch re-consent campaign (email + SMS)\n"
                        "4. Anonymize any post-2023 records that don't consent within 30 days\n"
                        "5. Log all actions in consent audit trail"
                    )
                    v.remediation_status = RemediationStatus.REQUIRES_HUMAN
                    v.needs_verification = True

        # --- Edge Case 2: RBI retention vs DPDP deletion conflict ---
        if retention_violations and consent_violations:
            self._log(
                "⚡ CONFLICT DETECTED: RBI mandates 7-year retention for financial records, "
                "but DPDP Act requires deletion when purpose is met or consent withdrawn. "
                "RESOLUTION: Apply regulatory hierarchy — RBI 7-year retention applies to "
                "financial columns (loan amounts, transaction history, account data). "
                "Non-financial PII (phone, email, Aadhaar) should be purged per DPDP "
                "timeline unless needed for the financial record's integrity. "
                "Implement column-level retention policies, not table-level.",
                {"conflict_type": "rbi_retention_vs_dpdp_deletion",
                 "edge_case": "retention_conflict"},
            )
            # ACTUALLY modify retention violations with column-level policy
            for v in retention_violations:
                v.remediation_action = (
                    "COLUMN-LEVEL RETENTION POLICY (RBI vs DPDP Conflict Resolved):\n"
                    "Financial columns (loan_amount, transaction_history): retain 7 years per RBI. "
                    "Non-financial PII (phone, email, aadhaar): purge per DPDP timeline.\n\n"
                    "Steps:\n"
                    "1. Classify columns as financial-regulatory vs non-financial PII\n"
                    "2. Financial columns: enforce 7-year retention per RBI mandate\n"
                    "3. Non-financial PII: apply DPDP deletion timeline (purpose fulfilled + 30 days)\n"
                    "4. Implement column-level retention jobs (NOT table-level)\n"
                    "5. Create audit trail for all retention/deletion actions\n"
                    "6. Quarterly review of column classifications with compliance team"
                )
                v.remediation_status = RemediationStatus.REQUIRES_HUMAN

        # --- Edge Case 3: PII in ML training data ---
        pii_violations = [v for v in violations if v.violation_type == ViolationType.PII_EXPOSURE]
        purpose_violations = [v for v in violations if v.violation_type == ViolationType.PURPOSE_LIMITATION]
        _ml_keywords = [
            "ml", "model", "training", "pipeline", "feature", "dataset",
            "inference", "prediction", "scoring", "algorithm", "neural",
            "sklearn", "tensorflow", "pytorch", "llm", "ai tool",
        ]
        ml_related = any(
            any(kw in v.description.lower() for kw in _ml_keywords)
            for v in pii_violations + purpose_violations
        )
        if ml_related or (pii_violations and purpose_violations):
            self._log(
                "⚡ EDGE CASE: PII detected in ML training data pipeline. "
                "Using Aadhaar/PAN as ML features constitutes ongoing processing "
                "requiring explicit consent under DPDP Act §4. Simple source masking "
                "is insufficient — training data must be anonymized at the pipeline level. "
                "RESOLUTION: Implement training data anonymization pipeline with "
                "differential privacy guarantees. Replace PII features with synthetic "
                "or tokenized equivalents. Audit existing models for PII memorization.",
                {"edge_case": "pii_in_ml_data", "regulation": "DPDP Act §4 & §8"},
            )
            # ADD a synthetic PURPOSE_LIMITATION violation for ML anonymization if not already present
            ml_anon_already_present = any(
                v.violation_type == ViolationType.PURPOSE_LIMITATION
                and "ml training data anonymization pipeline" in v.description.lower()
                for v in violations
            )
            if not ml_anon_already_present:
                ml_violation = Violation(
                    id=f"SYNTH-ML-ANON-{datetime.now().strftime('%Y%m%d%H%M%S')}",
                    violation_type=ViolationType.PURPOSE_LIMITATION,
                    severity=Severity.HIGH,
                    description=(
                        "ML training data anonymization pipeline required. "
                        "PII data (Aadhaar, PAN, phone) is being used in ML model training "
                        "without anonymization, violating purpose limitation under DPDP Act §4. "
                        "Training data must be anonymized with differential privacy guarantees."
                    ),
                    location="ml_pipeline/training_data",
                    detected_by=AgentRole.STRATEGIST,
                    regulatory_reference="DPDP Act 2023 §4, §8 - Purpose Limitation & Data Minimization",
                    confidence=0.85,
                    remediation_action=(
                        "IMPLEMENT ML DATA ANONYMIZATION PIPELINE:\n"
                        "1. Deploy differential privacy layer in ML training pipeline\n"
                        "2. Replace PII features with tokenized/synthetic equivalents\n"
                        "3. Audit existing trained models for PII memorization\n"
                        "4. Implement automated PII detection in feature engineering\n"
                        "5. Retrain models using anonymized data"
                    ),
                    remediation_status=RemediationStatus.REQUIRES_HUMAN,
                    needs_verification=True,
                )
                violations.append(ml_violation)
                self._log(
                    f"Added synthetic violation {ml_violation.id}: ML training data "
                    f"anonymization pipeline required (PURPOSE_LIMITATION).",
                    {"synthetic_violation": True, "edge_case": "pii_in_ml_data"},
                )

        # Check for operational vs compliance conflicts
        access_violations = [v for v in violations if v.violation_type == ViolationType.ACCESS_CONTROL]
        if access_violations:
            self._log(
                "Analyzing access control changes for operational impact. "
                "Service accounts with excessive privileges will be restricted, "
                "but changes must be staged to avoid service disruption.",
                {"conflict_type": "security_vs_operations"},
            )

        # --- LLM Catch-All: Ask Gemini for missed regulatory conflicts ---
        # Skip if LLM conflicts already exist (feedback loop iteration)
        has_llm_conflicts = any(v.id.startswith("LLM-CONFLICT-") for v in violations)
        if self.llm and getattr(self.llm, "is_available", False) and not has_llm_conflicts:
            try:
                conflict_summary = "\n".join(
                    f"- {v.violation_type.value} at {v.location}: {v.description[:150]}"
                    for v in violations[:15]
                )
                # Include Scout RAG context for richer regulatory grounding
                scout_ctx = getattr(self, "_scout_context", [])
                reg_context = "\n".join(
                    m.content[:400] for m in scout_ctx[:5]
                    if m.metadata.get("deep_analysis") or m.metadata.get("regulation")
                ) or "DPDP Act 2023, RBI IT Governance Guidelines, SEBI Compliance Requirements"
                conflict_prompt = (
                    "You are a regulatory compliance expert for Indian fintech (DPDP Act 2023, RBI, SEBI).\n\n"
                    f"REGULATORY CONTEXT (from RAG knowledge base):\n{reg_context}\n\n"
                    f"These violations were found by our rule engine:\n{conflict_summary}\n\n"
                    "What regulatory CONFLICTS between these violations did the rule engine miss? "
                    "For example: retention vs deletion, consent vs operational necessity, "
                    "data localization vs disaster recovery, etc.\n\n"
                    "Return a JSON array of objects, each with: "
                    '"description", "violation_type" (use exact names like "PII Exposure", '
                    '"Data Retention Violation", etc.), "severity" (critical/high/medium/low), '
                    '"regulation". Return ONLY valid JSON array, no markdown.'
                )

                resp = self.llm.generate(conflict_prompt)
                items = self._parse_llm_json(resp)
                if isinstance(items, dict):
                    # LLM returned object instead of array — try to extract array
                    items = items.get("conflicts", items.get("missed_conflicts", [items]))
                if isinstance(items, list):
                    type_map = {vt.value: vt for vt in ViolationType}
                    severity_map = {s.value: s for s in Severity}

                    added = 0
                    for item in items[:3]:  # cap at 3
                        vtype = type_map.get(item.get("violation_type"))
                        sev = severity_map.get(item.get("severity", "medium"))
                        if not vtype or not sev:
                            continue
                        base_risk = {
                            Severity.CRITICAL: 9.0, Severity.HIGH: 7.0,
                            Severity.MEDIUM: 5.0, Severity.LOW: 3.0,
                        }.get(sev, 5.0)
                        synth = Violation(
                            id=f"LLM-CONFLICT-{datetime.now().strftime('%Y%m%d%H%M%S')}-{added}",
                            violation_type=vtype,
                            severity=sev,
                            description=f"[LLM-CONFLICT] {item.get('description', 'Regulatory conflict detected')}",
                            location="infrastructure-wide",
                            detected_by=AgentRole.STRATEGIST,
                            regulatory_reference=item.get("regulation", "DPDP Act 2023 / RBI Guidelines"),
                            confidence=0.70,
                            risk_score=base_risk,
                            needs_verification=True,
                            remediation_action="Review regulatory conflict and determine resolution priority.",
                            remediation_status=RemediationStatus.REQUIRES_HUMAN,
                        )
                        violations.append(synth)
                        added += 1

                    if added:
                        self._log(
                            f"LLM conflict catch-all: identified {added} additional regulatory conflicts.",
                            {"llm_conflicts_added": added},
                        )
            except Exception as e:
                self._log(
                    f"LLM conflict catch-all failed ({e}), continuing with rule-based conflicts only.",
                    {"llm_conflict_error": str(e)},
                )

        return violations

    def _check_escalation(self, violations: list[Violation]):
        """Check violations against escalation thresholds (Track 5 requirement)."""
        for v in violations:
            escalation_target = None
            reason = ""

            # Low confidence + Critical/High severity → escalate to DPO
            if v.confidence < 0.7 and v.severity in (Severity.CRITICAL, Severity.HIGH):
                escalation_target = "DPO"
                reason = (
                    f"Low confidence ({v.confidence:.2f}) on {v.severity.value} violation. "
                    f"Requires Data Protection Officer review before remediation."
                )

            # Cross-border active violation → escalate to CISO (immediate)
            if v.violation_type == ViolationType.CROSS_BORDER and v.severity == Severity.CRITICAL:
                escalation_target = "CISO"
                reason = (
                    "Active cross-border data transfer violation detected. "
                    "Requires immediate CISO notification per RBI incident response."
                )

            # Shadow AI with high risk → escalate to CISO
            if v.violation_type == ViolationType.SHADOW_AI and v.severity == Severity.CRITICAL:
                escalation_target = "CISO"
                reason = (
                    "Critical Shadow AI data leak detected. "
                    "Active data exfiltration risk requires immediate security response."
                )

            if escalation_target:
                v.escalation_target = escalation_target
                v.remediation_status = RemediationStatus.ESCALATED
                self.escalated_violations.append({
                    "violation_id": v.id,
                    "target": escalation_target,
                    "reason": reason,
                    "severity": v.severity.value,
                    "confidence": v.confidence,
                })
                self._log(
                    f"🔔 ESCALATION: {v.id} ({v.violation_type.value}) → {escalation_target}. "
                    f"Reason: {reason}",
                    {"escalation": True, "target": escalation_target},
                )

        # Track 5: If Strategist can't resolve a conflict, mark REQUIRES_HUMAN
        conflicting = [
            v for v in violations
            if v.violation_type == ViolationType.DATA_RETENTION
            and any(
                cv.violation_type == ViolationType.CONSENT_MISSING
                and cv.location == v.location
                for cv in violations
            )
        ]
        for v in conflicting:
            if v.remediation_status not in (RemediationStatus.ESCALATED,):
                v.remediation_status = RemediationStatus.REQUIRES_HUMAN
                self._log(
                    f"⚠️ REQUIRES_HUMAN: {v.id} has unresolvable conflict between "
                    f"retention and consent requirements at same location. "
                    f"Human judgment needed for column-level policy decisions.",
                    {"requires_human": True},
                )

    def _compute_overall_confidence(self, violations: list[Violation]) -> float:
        """Compute overall confidence from actual violation data.

        Rules:
        - If avg violation confidence > 0.85 and no ambiguous findings -> 0.80
        - Each escalation or needs_verification reduces by 0.05
        - If all violations from high-confidence sources (>= 0.80) -> 0.75
        - Only falls below 0.7 (triggering feedback loop) when avg confidence < 0.7
        """
        if not violations:
            return 1.0

        avg_confidence = sum(v.confidence for v in violations) / len(violations)
        ambiguous = [v for v in violations if v.confidence < 0.7]
        needs_verify = [v for v in violations if v.needs_verification]
        escalation_count = len(self.escalated_violations)
        all_high_source = all(v.confidence >= 0.80 for v in violations)

        # Start with a base derived from the actual violation confidence
        if avg_confidence > 0.85 and not ambiguous:
            # High confidence across the board, no ambiguous findings
            base = 0.80
        elif all_high_source:
            # All from high-confidence sources but some may not be > 0.85 avg
            base = 0.75
        elif avg_confidence >= 0.7:
            # Moderate confidence - above feedback threshold
            base = 0.72
        else:
            # Low average confidence - should trigger feedback loop
            base = max(0.45, avg_confidence)

        # Reduce by 0.05 per escalation or needs_verification
        penalty = (escalation_count + len(needs_verify)) * 0.05
        overall = max(0.30, base - penalty)

        return round(overall, 2)

    def _llm_enhanced_analysis(
        self,
        violations: list[Violation],
        scout_context: list[AgentMessage],
    ) -> float:
        """Augment rule-based analysis with LLM reasoning if available.

        When LLM is available: asks Gemini for structured JSON analysis,
        creates synthetic Violation objects from missed edge cases, and
        returns actual LLM confidence assessment (clamped 0.5-0.95).
        When LLM is unavailable: returns 0.0 (caller uses max(data, llm)).
        """
        if self.llm is None or not getattr(self.llm, "is_available", False):
            self._log(
                "LLM not available — using data-driven confidence only.",
                {"llm_used": False},
            )
            return 0.0

        # Build context-rich prompt
        violations_text = "\n".join(
            f"- [{v.severity.value.upper()}] {v.violation_type.value} at {v.location}: "
            f"{v.description[:200]} (confidence: {v.confidence:.2f})"
            for v in violations[:20]
        )

        # Use richer RAG context — prioritize deep analysis and regulatory findings
        deep_analysis_msgs = [m for m in scout_context if m.metadata.get("deep_analysis")]
        other_msgs = [m for m in scout_context if not m.metadata.get("deep_analysis")]
        prioritized_scout = deep_analysis_msgs[:8] + other_msgs[:5]
        scout_text = "\n".join(
            msg.content[:600] for msg in prioritized_scout[:12]
        )

        prompt = f"""You are a compliance strategist analyzing infrastructure violations for an Indian fintech company.

VIOLATIONS DETECTED:
{violations_text}

REGULATORY CONTEXT FROM SCOUT RAG (ChromaDB-retrieved regulations):
{scout_text}

CONFLICT ANALYSIS:
- Retention vs deletion conflicts detected: {len(self.escalated_violations)} escalations
- Domain: Indian fintech (DPDP Act 2023, RBI Guidelines, SEBI)

Return a JSON object with exactly this structure (no markdown fencing):
{{
  "confidence_assessment": <float 0.0 to 1.0 — your confidence in the automated analysis>,
  "missed_edge_cases": [
    {{
      "description": "<what was missed>",
      "violation_type": "<one of: PII Exposure, Data Retention Violation, Missing Consent Records, Access Control Breach, Shadow AI Data Leak, Encryption Gap, Missing Audit Trail, Cross-Border Data Transfer, Data Minimization Violation, Purpose Limitation Breach>",
      "severity": "<critical/high/medium/low>",
      "regulation": "<applicable regulation section>",
      "remediation_suggestion": "<specific fix>"
    }}
  ],
  "conflict_analysis": ["<regulatory conflict string>"],
  "executive_insight": "<2-3 sentence executive summary of the overall compliance posture>"
}}

Be specific and actionable. Focus on Indian regulatory context (DPDP Act 2023, RBI, SEBI). Return ONLY valid JSON."""

        try:
            response = self.llm.generate(prompt)

            # Robust JSON parsing with repair
            parsed = self._parse_llm_json(response)

            # Extract confidence (clamped 0.5-0.95)
            raw_confidence = float(parsed.get("confidence_assessment", 0.75))
            llm_confidence = max(0.5, min(0.95, raw_confidence))

            # Create synthetic violations from missed edge cases
            llm_violations_added = 0
            type_map = {vt.value: vt for vt in ViolationType}
            severity_map = {s.value: s for s in Severity}

            for edge_case in parsed.get("missed_edge_cases", [])[:5]:  # cap at 5
                vtype = type_map.get(edge_case.get("violation_type"))
                sev = severity_map.get(edge_case.get("severity", "medium"))
                if not vtype or not sev:
                    continue

                desc = edge_case.get("description", "LLM-identified edge case")
                base_risk = {
                    Severity.CRITICAL: 9.0, Severity.HIGH: 7.0,
                    Severity.MEDIUM: 5.0, Severity.LOW: 3.0,
                }.get(sev, 5.0)
                synth_violation = Violation(
                    id=f"LLM-{datetime.now().strftime('%Y%m%d%H%M%S')}-{llm_violations_added}",
                    violation_type=vtype,
                    severity=sev,
                    description=f"[LLM-DETECTED] {desc}",
                    location="infrastructure-wide",
                    detected_by=AgentRole.STRATEGIST,
                    regulatory_reference=edge_case.get("regulation", "DPDP Act 2023"),
                    confidence=0.70,
                    risk_score=base_risk,
                    needs_verification=True,
                    remediation_action=edge_case.get("remediation_suggestion", "Review required."),
                    remediation_status=RemediationStatus.REQUIRES_HUMAN,
                )
                violations.append(synth_violation)
                llm_violations_added += 1

            # Log conflicts
            conflicts = parsed.get("conflict_analysis", [])
            if conflicts:
                self._log(
                    f"LLM Conflict Analysis:\n" + "\n".join(f"  - {c}" for c in conflicts),
                    {"llm_conflicts": len(conflicts)},
                )

            # Log executive insight
            insight = parsed.get("executive_insight", "")
            self._log(
                f"LLM-ENHANCED ANALYSIS (confidence: {llm_confidence:.2f}):\n"
                f"{insight}\n"
                f"Added {llm_violations_added} synthetic violations from LLM edge-case detection.",
                {"llm_used": True, "confidence": llm_confidence,
                 "synthetic_violations": llm_violations_added},
            )

            # Store count for executive summary
            self._llm_findings_count = llm_violations_added

            return llm_confidence

        except Exception as e:
            self._log(
                f"LLM analysis failed ({e}), falling back to data-driven confidence.",
                {"llm_used": False, "llm_error": str(e)},
            )
            return 0.0

    def _determine_remediation(self, violations: list[Violation]) -> list[Violation]:
        """Determine specific remediation actions for each violation."""
        remediation_map = {
            ViolationType.ENCRYPTION_GAP: self._remediate_encryption,
            ViolationType.PII_EXPOSURE: self._remediate_pii_exposure,
            ViolationType.CONSENT_MISSING: self._remediate_consent,
            ViolationType.DATA_RETENTION: self._remediate_retention,
            ViolationType.ACCESS_CONTROL: self._remediate_access,
            ViolationType.SHADOW_AI: self._remediate_shadow_ai,
            ViolationType.AUDIT_TRAIL: self._remediate_audit,
            ViolationType.CROSS_BORDER: self._remediate_cross_border,
            ViolationType.DATA_MINIMIZATION: self._remediate_minimization,
            ViolationType.PURPOSE_LIMITATION: self._remediate_purpose,
        }

        for v in violations:
            # Skip violations already handled by edge case logic or escalation
            if v.remediation_status in (
                RemediationStatus.ESCALATED,
                RemediationStatus.REQUIRES_HUMAN,
            ):
                continue

            handler = remediation_map.get(v.violation_type)
            if handler:
                handler(v)
            else:
                v.remediation_action = "Manual review required. Escalating to compliance team."
                v.remediation_status = RemediationStatus.REQUIRES_HUMAN

        return violations

    def _remediate_encryption(self, v: Violation):
        columns = [f.location.split(".")[-1] for f in v.pii_findings] if v.pii_findings else ["affected columns"]
        v.remediation_action = (
            f"AUTOMATED FIX: Apply AES-256 column-level encryption to: {', '.join(columns)}.\n"
            f"Steps:\n"
            f"1. Generate encryption key via KMS\n"
            f"2. Create encrypted shadow columns\n"
            f"3. Migrate data with online encryption (zero-downtime)\n"
            f"4. Update application queries to use encrypted columns\n"
            f"5. Drop unencrypted columns after verification"
        )
        v.remediation_status = RemediationStatus.PENDING

    def _remediate_pii_exposure(self, v: Violation):
        if "api" in v.location.lower() or "response" in v.description.lower():
            v.remediation_action = (
                "AUTOMATED FIX: Implement response-level PII masking.\n"
                "Steps:\n"
                "1. Add PII masking middleware to API gateway\n"
                "2. Configure field-level masking rules (Aadhaar: XXXX-XXXX-1234)\n"
                "3. Implement role-based unmasking for authorized users\n"
                "4. Add PII scrubbing to log pipeline"
            )
            v.remediation_status = RemediationStatus.PENDING
        elif "log" in v.location.lower() or "log" in v.description.lower():
            v.remediation_action = (
                "AUTOMATED FIX: Deploy PII scrubbing in log pipeline.\n"
                "Steps:\n"
                "1. Add regex-based PII filter to log ingestion\n"
                "2. Retroactively scrub existing logs\n"
                "3. Configure log shipping to exclude PII fields\n"
                "4. Alert on any PII detected in new log entries"
            )
            v.remediation_status = RemediationStatus.PENDING
        else:
            v.remediation_action = (
                "Apply data masking and access controls to prevent PII exposure.\n"
                "Review data flow and implement field-level security."
            )
            v.remediation_status = RemediationStatus.PENDING

    def _remediate_consent(self, v: Violation):
        v.remediation_action = (
            "REQUIRES HUMAN DECISION + AUTOMATED SUPPORT:\n"
            "Option A: Send consent re-collection campaign to affected users\n"
            "  - Generate consent request emails/SMS\n"
            "  - Track consent responses\n"
            "  - Anonymize records that don't consent within 30 days\n\n"
            "Option B: Anonymize all records without consent immediately\n"
            "  - Replace PII with anonymized tokens\n"
            "  - Maintain operational data in anonymized form\n"
            "  - Delete original PII\n\n"
            "RECOMMENDATION: Option A for records < 1 year old, Option B for older records."
        )
        v.remediation_status = RemediationStatus.REQUIRES_HUMAN

    def _remediate_retention(self, v: Violation):
        v.remediation_action = (
            "AUTOMATED FIX: Implement data lifecycle management.\n"
            "Steps:\n"
            "1. Define retention policy: Customer data = 3 years post-account closure\n"
            "   Financial records = 7 years (RBI requirement)\n"
            "2. Create automated purge job (scheduled weekly)\n"
            "3. Maintain deletion audit log\n"
            "4. Handle cascading deletions across related tables\n"
            "5. Verify backup purging aligns with retention policy\n"
            "NOTE: Column-level policies — retain financial columns for 7yr, purge PII per DPDP."
        )
        v.remediation_status = RemediationStatus.PENDING

    def _remediate_access(self, v: Violation):
        v.remediation_action = (
            "AUTOMATED FIX: Tighten access controls.\n"
            "Steps:\n"
            "1. Enforce MFA for all database and production access\n"
            "2. Revoke excessive service account privileges\n"
            "3. Implement quarterly access certification workflow\n"
            "4. Enable automatic session timeout (5 min)\n"
            "5. Apply principle of least privilege to all accounts"
        )
        v.remediation_status = RemediationStatus.PENDING

    def _remediate_shadow_ai(self, v: Violation):
        v.remediation_action = (
            "REQUIRES IMMEDIATE ACTION:\n"
            "1. Deploy DLP rules to block data paste to external AI tools\n"
            "2. Configure network-level blocking of unauthorized AI APIs\n"
            "3. Deploy approved internal AI assistant with data guardrails\n"
            "4. Mandatory employee training on data handling with AI tools\n"
            "5. Implement clipboard monitoring for PII patterns"
        )
        v.remediation_status = RemediationStatus.ESCALATED

    def _remediate_audit(self, v: Violation):
        v.remediation_action = (
            "AUTOMATED FIX: Enable comprehensive audit logging.\n"
            "Steps:\n"
            "1. Enable database audit logging (all DML operations)\n"
            "2. Configure tamper-evident log storage (append-only)\n"
            "3. Set retention to 5 years (RBI requirement)\n"
            "4. Deploy real-time log monitoring and alerting\n"
            "5. Create audit dashboard for compliance reporting"
        )
        v.remediation_status = RemediationStatus.PENDING

    def _remediate_cross_border(self, v: Violation):
        v.remediation_action = (
            "CRITICAL - IMMEDIATE ACTION REQUIRED:\n"
            "1. Disable cross-region replication to non-India regions\n"
            "2. Purge any data copies in overseas regions\n"
            "3. Reconfigure CDN to exclude PII from global cache\n"
            "4. Audit all third-party data sharing agreements\n"
            "5. Implement geo-fencing for all data storage"
        )
        v.remediation_status = RemediationStatus.ESCALATED

    def _remediate_minimization(self, v: Violation):
        v.remediation_action = (
            "AUTOMATED FIX: Implement data minimization.\n"
            "Steps:\n"
            "1. Audit API responses and remove unnecessary PII fields\n"
            "2. Implement GraphQL-style field selection\n"
            "3. Create purpose-specific API views\n"
            "4. Add response filtering middleware\n"
            "5. Review bulk export endpoints and restrict fields"
        )
        v.remediation_status = RemediationStatus.PENDING

    def _remediate_purpose(self, v: Violation):
        v.remediation_action = (
            "REQUIRES REVIEW + AUTOMATED ENFORCEMENT:\n"
            "1. Tag all data with original collection purpose\n"
            "2. Implement purpose-based access policies\n"
            "3. Block cross-purpose data sharing at database level\n"
            "4. Audit ML training data for purpose compliance\n"
            "5. Re-collect consent for any new processing purposes"
        )
        v.remediation_status = RemediationStatus.REQUIRES_HUMAN

    def _generate_executive_summary(self, violations: list[Violation]):
        """Generate an executive-level summary of findings."""
        critical = [v for v in violations if v.severity == Severity.CRITICAL]
        high = [v for v in violations if v.severity == Severity.HIGH]
        auto_fix = [v for v in violations if v.remediation_status == RemediationStatus.PENDING]
        human_needed = [v for v in violations if v.remediation_status in (
            RemediationStatus.REQUIRES_HUMAN, RemediationStatus.ESCALATED
        )]

        # Estimate penalty exposure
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
        max_penalty = max(
            (penalty_map.get(v.violation_type, 0) for v in violations),
            default=0,
        )

        avg_confidence = (
            sum(v.confidence for v in violations) / len(violations)
            if violations else 0.0
        )

        # LLM contribution line
        llm_count = getattr(self, "_llm_findings_count", 0)
        llm_line = ""
        if llm_count > 0:
            llm_model_name = getattr(self.llm, "model_info", "LLM") if self.llm else "LLM"
            llm_line = f"\nLLM-Enhanced: {llm_count} additional findings via {llm_model_name}"

        summary_text = (
            f"EXECUTIVE SUMMARY\n"
            f"{'=' * 40}\n"
            f"Total violations detected: {len(violations)}\n"
            f"  Critical: {len(critical)}\n"
            f"  High: {len(high)}\n"
            f"  Medium: {len(violations) - len(critical) - len(high)}\n\n"
            f"Remediation breakdown:\n"
            f"  Auto-fixable: {len(auto_fix)} violations\n"
            f"  Requires human decision: {len(human_needed)} violations\n"
            f"  Escalated: {len(self.escalated_violations)} violations\n\n"
            f"Average detection confidence: {avg_confidence:.2f}\n"
            f"Maximum regulatory penalty exposure: Rs. {max_penalty} crore"
        )

        if critical:
            summary_text += (
                f"\nTop risk: {critical[0].violation_type.value} "
                f"(Score: {critical[0].risk_score:.1f}/10)"
            )

        summary_text += llm_line

        self._log(
            summary_text,
            {"type": "executive_summary", "escalations": len(self.escalated_violations),
             "llm_findings": llm_count},
        )

    def get_llm_analysis(self, violations: list[Violation]) -> str:
        """Use LLM for deeper analysis if available."""
        if self.llm is None:
            return self._generate_rule_based_analysis(violations)

        prompt = self._build_analysis_prompt(violations)
        try:
            response = self.llm.generate(prompt)
            return response
        except Exception:
            return self._generate_rule_based_analysis(violations)

    def _generate_rule_based_analysis(self, violations: list[Violation]) -> str:
        """Rule-based analysis when LLM is not available."""
        critical = [v for v in violations if v.severity == Severity.CRITICAL]

        analysis = "## Strategist Analysis Report\n\n"
        analysis += f"### Risk Overview\n"
        analysis += f"Analyzed {len(violations)} violations across the infrastructure.\n\n"

        if critical:
            analysis += "### Critical Findings Requiring Immediate Action\n\n"
            for i, v in enumerate(critical[:5], 1):
                analysis += f"**{i}. {v.violation_type.value}** (Risk: {v.risk_score:.1f}/10, Confidence: {v.confidence:.2f})\n"
                analysis += f"   - Location: `{v.location}`\n"
                analysis += f"   - Issue: {v.description[:200]}\n"
                analysis += f"   - Regulation: {v.regulatory_reference}\n"
                analysis += f"   - Action: {v.remediation_action[:150]}...\n\n"

        analysis += "### Recommended Priority Order\n\n"
        analysis += "1. **Immediate** (0-24 hours): Cross-border data transfers, Shadow AI leaks\n"
        analysis += "2. **Urgent** (1-7 days): PII encryption gaps, Consent remediation\n"
        analysis += "3. **Important** (1-30 days): Access control hardening, Audit trail gaps\n"
        analysis += "4. **Planned** (30-90 days): Data retention automation, Purpose limitation enforcement\n"

        return analysis

    def _build_analysis_prompt(self, violations: list[Violation]) -> str:
        """Build prompt for LLM analysis."""
        violations_text = "\n".join(
            f"- [{v.severity.value.upper()}] {v.violation_type.value} at {v.location}: {v.description[:200]}"
            for v in violations[:20]
        )

        return f"""You are a compliance strategist analyzing infrastructure violations for an Indian fintech company.

VIOLATIONS DETECTED:
{violations_text}

REGULATORY CONTEXT:
- DPDP Act 2023 (penalties up to Rs.250 crore)
- RBI IT Governance Guidelines
- SEBI Compliance Requirements

Provide:
1. Risk assessment with business impact
2. Priority-ordered remediation plan
3. Conflict resolution for competing requirements
4. Timeline recommendations
5. Resource requirements

Be specific and actionable. Focus on Indian regulatory context."""
