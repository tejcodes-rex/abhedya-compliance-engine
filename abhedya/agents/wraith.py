"""Agent B: The Wraith - Adversarial Auditor Agent.

Performs continuous reconnaissance across infrastructure.
Identifies dark PII, unauthorized data flows, and compliance gaps.
"""

from __future__ import annotations
import json
import re
from datetime import datetime
from pathlib import Path

from ..utils.models import (
    AgentMessage, AgentRole, PIIFinding, RemediationStatus, Severity, Violation, ViolationType
)


# PII detection patterns for Indian context
PII_PATTERNS = {
    "Aadhaar": {
        "pattern": r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b",
        "description": "12-digit Aadhaar number",
    },
    "PAN": {
        "pattern": r"\b[A-Z]{5}\d{4}[A-Z]\b",
        "description": "PAN card number (XXXXX0000X)",
    },
    "Phone": {
        "pattern": r"\b(?:\+91[\s-]?)?[6-9]\d{9}\b",
        "description": "Indian mobile number",
    },
    "Email": {
        "pattern": r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",
        "description": "Email address",
    },
    "IFSC": {
        "pattern": r"\b[A-Z]{4}0[A-Z0-9]{6}\b",
        "description": "Bank IFSC code",
    },
    "Credit Card": {
        "pattern": r"\b(?:\d{4}[\s-]?){3}\d{4}\b",
        "description": "Credit/Debit card number",
    },
    "Passport": {
        "pattern": r"\b[A-Z]\d{7}\b",
        "description": "Indian passport number",
    },
    "GST": {
        "pattern": r"\b\d{2}[A-Z]{5}\d{4}[A-Z]\d[Z][A-Z0-9]\b",
        "description": "GST registration number",
    },
}


class WraithAgent:
    """Adversarial Auditor Agent for continuous infrastructure scanning."""

    def __init__(self):
        self.role = AgentRole.WRAITH
        self.pii_patterns = PII_PATTERNS
        self.findings: list[PIIFinding] = []
        self.violations: list[Violation] = []
        self._violation_counter = 0

    def _next_violation_id(self) -> str:
        self._violation_counter += 1
        return f"VIO-{self._violation_counter:04d}"

    def scan_infrastructure(self, infra_data: dict) -> list[Violation]:
        """Perform full infrastructure scan and return violations."""
        self.violations = []
        self.findings = []

        assets = infra_data.get("assets", [])

        if not assets:
            return self.violations

        for asset in assets:
            asset_type = asset.get("asset_type", "")
            if asset_type == "database":
                self._scan_database(asset)
            elif asset_type == "api":
                self._scan_api(asset)
            elif asset_type == "service":
                self._scan_service(asset)
            elif asset_type == "storage":
                self._scan_storage(asset)
            # Unknown asset types are silently skipped — Strategist LLM may catch gaps

        # Check network-level issues
        self._scan_network(infra_data.get("network", {}))

        # Track 5 requirement: mark low-confidence violations for verification
        for v in self.violations:
            if v.confidence < 0.5:
                v.needs_verification = True
                v.remediation_status = RemediationStatus.REQUIRES_HUMAN

        return self.violations

    def _scan_database(self, asset: dict):
        """Scan database assets for compliance violations."""
        asset_name = asset.get("name", "unknown_db")

        for table in asset.get("tables", []):
            table_name = table.get("name", "unknown_table")

            # Check for unencrypted PII columns
            encryption_info = table.get("encryption", "none").lower()
            for col in table.get("columns", []):
                if col.get("pii") and col["name"].lower() not in encryption_info:
                    pii_type = col.get("pii_type", "Unknown")
                    finding = PIIFinding(
                        location=f"{asset_name}.{table_name}.{col['name']}",
                        pii_type=pii_type,
                        context=f"Column contains {pii_type} data without encryption",
                        is_protected=False,
                        encryption_status="unencrypted",
                    )
                    self.findings.append(finding)

            # Check for unencrypted PII - create violation
            unencrypted_pii = [
                f for f in self.findings
                if f.location.startswith(f"{asset_name}.{table_name}")
                and f.encryption_status == "unencrypted"
            ]
            if unencrypted_pii:
                self.violations.append(Violation(
                    id=self._next_violation_id(),
                    violation_type=ViolationType.ENCRYPTION_GAP,
                    severity=Severity.CRITICAL,
                    description=f"Found {len(unencrypted_pii)} PII columns without encryption in "
                                f"{asset_name}.{table_name}: "
                                f"{', '.join(f.location.split('.')[-1] for f in unencrypted_pii)}",
                    location=f"{asset_name}.{table_name}",
                    detected_by=self.role,
                    regulatory_reference="DPDP Act Section 8(2) - Reasonable security safeguards",
                    pii_findings=unencrypted_pii,
                    risk_score=9.2,
                    confidence=0.95,  # PII regex exact match
                ))

            # Check for issues listed in the asset
            for issue in table.get("issues", []):
                issue_lower = issue.lower()
                if "consent" in issue_lower and ("null" in issue_lower or "missing" in issue_lower):
                    self.violations.append(Violation(
                        id=self._next_violation_id(),
                        violation_type=ViolationType.CONSENT_MISSING,
                        severity=Severity.CRITICAL,
                        description=issue,
                        location=f"{asset_name}.{table_name}",
                        detected_by=self.role,
                        regulatory_reference="DPDP Act Section 4 & 6 - Consent requirements",
                        risk_score=9.5,
                        confidence=0.85,  # Issue from JSON issues field
                    ))
                elif "retention" in issue_lower or "purge" in issue_lower or "old" in issue_lower:
                    self.violations.append(Violation(
                        id=self._next_violation_id(),
                        violation_type=ViolationType.DATA_RETENTION,
                        severity=Severity.HIGH,
                        description=issue,
                        location=f"{asset_name}.{table_name}",
                        detected_by=self.role,
                        regulatory_reference="DPDP Act Section 8(4) - Data erasure obligations",
                        risk_score=7.8,
                        confidence=0.85,  # Issue from JSON issues field
                    ))
                elif "audit" in issue_lower and "trail" in issue_lower:
                    self.violations.append(Violation(
                        id=self._next_violation_id(),
                        violation_type=ViolationType.AUDIT_TRAIL,
                        severity=Severity.HIGH,
                        description=issue,
                        location=f"{asset_name}.{table_name}",
                        detected_by=self.role,
                        regulatory_reference="RBI Guidelines - Audit Trail Framework",
                        risk_score=7.5,
                        confidence=0.90,  # Inferred from missing config
                    ))
                elif "pii" in issue_lower:
                    self.violations.append(Violation(
                        id=self._next_violation_id(),
                        violation_type=ViolationType.PII_EXPOSURE,
                        severity=Severity.HIGH,
                        description=issue,
                        location=f"{asset_name}.{table_name}",
                        detected_by=self.role,
                        regulatory_reference="DPDP Act Section 8(2)",
                        risk_score=8.0,
                        confidence=0.85,  # Issue from JSON issues field
                    ))

        # Check access control issues
        access = asset.get("access_controls", {})
        for issue in access.get("issues", []):
            self.violations.append(Violation(
                id=self._next_violation_id(),
                violation_type=ViolationType.ACCESS_CONTROL,
                severity=Severity.HIGH,
                description=issue,
                location=f"{asset.get('name', 'unknown')}.access_controls",
                detected_by=self.role,
                regulatory_reference="RBI IT Governance - Access Control Framework",
                risk_score=7.0,
                confidence=0.90,  # Inferred from missing config
            ))

        # Check backup/localization issues
        backup = asset.get("backup", {})
        for issue in backup.get("issues", []):
            if "localization" in issue.lower() or "region" in issue.lower():
                self.violations.append(Violation(
                    id=self._next_violation_id(),
                    violation_type=ViolationType.CROSS_BORDER,
                    severity=Severity.CRITICAL,
                    description=issue,
                    location=f"{asset.get('name', 'unknown')}.backup",
                    detected_by=self.role,
                    regulatory_reference="RBI Data Localization Circular",
                    risk_score=9.8,
                    confidence=0.95,  # Explicit cross-region config detected
                ))

    def _scan_api(self, asset: dict):
        """Scan API endpoints for compliance violations."""
        asset_name = asset.get("name", "unknown_api")

        for endpoint in asset.get("endpoints", []):
            path = endpoint.get("path", "")
            for issue in endpoint.get("issues", []):
                issue_lower = issue.lower()

                if "aadhaar" in issue_lower or "pan" in issue_lower or "pii" in issue_lower:
                    severity = Severity.CRITICAL
                    vtype = ViolationType.PII_EXPOSURE
                    ref = "DPDP Act Section 8(2)"
                    score = 9.0
                elif "rate limit" in issue_lower or "enumeration" in issue_lower:
                    severity = Severity.HIGH
                    vtype = ViolationType.ACCESS_CONTROL
                    ref = "RBI Cybersecurity Framework"
                    score = 7.5
                elif "audit" in issue_lower or "logging" in issue_lower:
                    severity = Severity.HIGH
                    vtype = ViolationType.AUDIT_TRAIL
                    ref = "RBI Guidelines - Audit Trail"
                    score = 7.0
                elif "purpose" in issue_lower or "minimization" in issue_lower or "bulk" in issue_lower:
                    severity = Severity.HIGH
                    vtype = ViolationType.DATA_MINIMIZATION
                    ref = "DPDP Act Section 4(3)"
                    score = 7.5
                elif "mfa" in issue_lower or "key" in issue_lower:
                    severity = Severity.HIGH
                    vtype = ViolationType.ACCESS_CONTROL
                    ref = "RBI IT Governance"
                    score = 7.0
                else:
                    severity = Severity.MEDIUM
                    vtype = ViolationType.PII_EXPOSURE
                    ref = "DPDP Act"
                    score = 5.5

                self.violations.append(Violation(
                    id=self._next_violation_id(),
                    violation_type=vtype,
                    severity=severity,
                    description=f"[{endpoint.get('method', '?')} {path}] {issue}",
                    location=f"{asset_name}{path}",
                    detected_by=self.role,
                    regulatory_reference=ref,
                    risk_score=score,
                    confidence=0.85,  # Issue from JSON issues field
                ))

        # Check logging issues
        logging_config = asset.get("logging", {})
        for issue in logging_config.get("issues", []):
            self.violations.append(Violation(
                id=self._next_violation_id(),
                violation_type=ViolationType.PII_EXPOSURE,
                severity=Severity.HIGH,
                description=f"[Logging] {issue}",
                location=f"{asset_name}.logging",
                detected_by=self.role,
                regulatory_reference="DPDP Act Section 8(2)",
                risk_score=8.0,
                confidence=0.85,  # Issue from JSON issues field
            ))

    def _scan_service(self, asset: dict):
        """Scan services for compliance violations."""
        asset_name = asset.get("name", "unknown_service")

        # Check data flows
        for flow in asset.get("data_flows", []):
            for issue in flow.get("issues", []):
                issue_lower = issue.lower()
                if "consent" in issue_lower:
                    vtype = ViolationType.PURPOSE_LIMITATION
                    severity = Severity.CRITICAL
                    score = 9.0
                elif "anonymiz" in issue_lower or "pii" in issue_lower:
                    vtype = ViolationType.PII_EXPOSURE
                    severity = Severity.CRITICAL
                    score = 8.5
                else:
                    vtype = ViolationType.PII_EXPOSURE
                    severity = Severity.HIGH
                    score = 7.0

                self.violations.append(Violation(
                    id=self._next_violation_id(),
                    violation_type=vtype,
                    severity=severity,
                    description=f"[Data Flow: {flow.get('source', '?')} → {flow.get('destination', '?')}] {issue}",
                    location=f"{asset_name}.data_flows",
                    detected_by=self.role,
                    regulatory_reference="DPDP Act Section 4 & 8",
                    risk_score=score,
                    confidence=0.85,  # Issue from JSON issues field
                ))

        # Check shadow AI
        shadow_ai = asset.get("shadow_ai", {})
        for tool in shadow_ai.get("detected_tools", []):
            # Edge Case 4: Shadow AI with approved classification
            # If tool used only with non-PII code/config, reduce severity
            usage = tool.get("usage", "").lower()
            is_code_only = any(kw in usage for kw in [
                "infrastructure", "code review", "non-pii", "config",
                "production config", "developer", "code", "devops",
            ]) and not any(pii in usage for pii in [
                "customer", "pii", "personal", "aadhaar", "pan", "phone",
            ])
            shadow_severity = Severity.MEDIUM if is_code_only else (
                Severity.CRITICAL if tool.get("risk") == "HIGH" else Severity.HIGH
            )
            shadow_confidence = 0.60 if is_code_only else 0.90

            self.violations.append(Violation(
                id=self._next_violation_id(),
                violation_type=ViolationType.SHADOW_AI,
                severity=shadow_severity,
                description=(
                    f"Shadow AI detected: {tool['tool']} - {tool.get('usage', 'Unknown usage')}"
                    + (" [REDUCED: non-PII usage detected, but still requires policy review]" if is_code_only else "")
                ),
                location=f"{asset_name}.shadow_ai.{tool['tool']}",
                detected_by=self.role,
                regulatory_reference="DPDP Act Section 8 - Data breach via unauthorized external processing",
                risk_score=5.0 if is_code_only else (9.0 if tool.get("risk") == "HIGH" else 7.0),
                confidence=shadow_confidence,
            ))

    def _scan_storage(self, asset: dict):
        """Scan storage assets for compliance violations."""
        asset_name = asset.get("name", "unknown_storage")

        for bucket in asset.get("buckets", []):
            bucket_name = bucket.get("name", "unknown")
            for issue in bucket.get("issues", []):
                issue_lower = issue.lower()
                if "retention" in issue_lower or "purge" in issue_lower:
                    vtype = ViolationType.DATA_RETENTION
                    severity = Severity.HIGH
                    score = 7.5
                elif "encrypt" in issue_lower or "plain" in issue_lower:
                    vtype = ViolationType.ENCRYPTION_GAP
                    severity = Severity.CRITICAL
                    score = 8.5
                elif "third-party" in issue_lower or "vendor" in issue_lower:
                    vtype = ViolationType.CROSS_BORDER
                    severity = Severity.HIGH
                    score = 8.0
                elif "access" in issue_lower or "logging" in issue_lower:
                    vtype = ViolationType.AUDIT_TRAIL
                    severity = Severity.MEDIUM
                    score = 6.0
                else:
                    vtype = ViolationType.PII_EXPOSURE
                    severity = Severity.MEDIUM
                    score = 6.0

                self.violations.append(Violation(
                    id=self._next_violation_id(),
                    violation_type=vtype,
                    severity=severity,
                    description=f"[{bucket_name}] {issue}",
                    location=f"{asset_name}.{bucket_name}",
                    detected_by=self.role,
                    regulatory_reference="DPDP Act Section 8",
                    risk_score=score,
                    confidence=0.85,  # Issue from JSON issues field
                ))

    def _scan_network(self, network: dict):
        """Scan network configuration for compliance issues."""
        for issue in network.get("issues", []):
            issue_lower = issue.lower()
            if "pii" in issue_lower or "cache" in issue_lower:
                vtype = ViolationType.CROSS_BORDER
                severity = Severity.HIGH
                score = 8.0
            elif "mfa" in issue_lower or "vpn" in issue_lower:
                vtype = ViolationType.ACCESS_CONTROL
                severity = Severity.HIGH
                score = 7.5
            elif "segmentation" in issue_lower:
                vtype = ViolationType.ACCESS_CONTROL
                severity = Severity.MEDIUM
                score = 6.5
            else:
                vtype = ViolationType.ACCESS_CONTROL
                severity = Severity.MEDIUM
                score = 5.0

            self.violations.append(Violation(
                id=self._next_violation_id(),
                violation_type=vtype,
                severity=severity,
                description=f"[Network] {issue}",
                location="network",
                detected_by=self.role,
                regulatory_reference="RBI Cybersecurity Framework",
                risk_score=score,
                confidence=0.60,  # Ambiguous/edge case - network level
            ))

    def scan_text_for_pii(self, text: str) -> list[PIIFinding]:
        """Scan arbitrary text for PII patterns (NER-based detection)."""
        findings = []
        for pii_type, config in self.pii_patterns.items():
            matches = re.finditer(config["pattern"], text)
            for match in matches:
                findings.append(PIIFinding(
                    location="text_scan",
                    pii_type=pii_type,
                    context=f"Found {config['description']}: ...{text[max(0,match.start()-20):match.end()+20]}...",
                    is_protected=False,
                ))
        return findings

    def get_scan_summary(self) -> dict:
        """Get a summary of the scan results."""
        severity_counts = {}
        type_counts = {}

        for v in self.violations:
            severity_counts[v.severity.value] = severity_counts.get(v.severity.value, 0) + 1
            type_counts[v.violation_type.value] = type_counts.get(v.violation_type.value, 0) + 1

        return {
            "total_violations": len(self.violations),
            "total_pii_findings": len(self.findings),
            "by_severity": severity_counts,
            "by_type": type_counts,
            "critical_count": severity_counts.get("critical", 0),
            "high_count": severity_counts.get("high", 0),
        }
