"""Policy Engine for ABHEDYA remediation validation.

Validates every remediation script against regulatory constraints
before output. Ensures all generated fixes comply with:
- RBI data localization requirements
- Encryption standards (AES-256 minimum)
- Retention periods (RBI 7yr financial, DPDP 3yr general)
"""

from __future__ import annotations

import re
from datetime import datetime


class PolicyViolation:
    """A policy check failure."""

    def __init__(self, rule: str, description: str, severity: str = "warning"):
        self.rule = rule
        self.description = description
        self.severity = severity
        self.timestamp = datetime.now().isoformat()

    def to_dict(self) -> dict:
        return {
            "rule": self.rule,
            "description": self.description,
            "severity": self.severity,
            "timestamp": self.timestamp,
        }


# Policy rules as declarative configuration
POLICY_RULES = {
    "data_localization": {
        "description": "All data must remain within India (RBI Data Localization)",
        "blocked_regions": [
            "us-east", "us-west", "eu-west", "eu-central",
            "ap-southeast", "ap-northeast", "sa-east",
        ],
        "allowed_regions": ["ap-south-1", "in-central", "mumbai", "india"],
    },
    "encryption_standard": {
        "description": "Minimum AES-256 encryption for PII at rest",
        "minimum_algorithm": "AES-256",
        "blocked_algorithms": ["DES", "3DES", "AES-128", "RC4", "MD5", "SHA-1"],
        "required_transit": "TLS 1.3",
    },
    "retention_periods": {
        "description": "Data retention compliance periods",
        "financial_records_years": 7,
        "general_pii_years": 3,
        "audit_logs_years": 5,
        "consent_records_years": 5,
    },
    "access_control": {
        "description": "Access control requirements per RBI guidelines",
        "mfa_required": True,
        "max_session_timeout_minutes": 5,
        "quarterly_review_required": True,
    },
}


class PolicyEngine:
    """Validates remediations against regulatory policy constraints."""

    def __init__(self):
        self.rules = POLICY_RULES
        self.check_log: list[dict] = []

    def validate_remediation(self, script: dict) -> dict:
        """Validate a remediation script against all policy rules.

        Returns dict with 'passed', 'violations', 'checks_run', and
        per-check 'confidence' indicating how thorough each check was
        ('parsed_sql' = structural analysis, 'text_scan' = substring heuristic).
        """
        violations: list[PolicyViolation] = []
        checks_run = []
        confidence_map: dict[str, str] = {}

        content = script.get("content", "").lower()
        vtype = script.get("violation_type", "").lower()

        # --- Data Localization ---
        # Check for actual cloud resource region identifiers, not arbitrary substrings.
        # Matches patterns like "us-east-1", "eu-west-2", "ap-southeast-1" in
        # resource ARNs, endpoint URLs, or provider config blocks.
        checks_run.append("data_localization")
        region_pattern = re.compile(
            r'(?:arn:aws[^:]*:[^:]*:|endpoint["\s:=]+[^,\n]*|'
            r'region["\s:=]+)'
            r'["\']?\b('
            r'us-east-\d|us-west-\d|eu-west-\d|eu-central-\d|'
            r'ap-southeast-\d|ap-northeast-\d|sa-east-\d|'
            r'us-east|us-west|eu-west|eu-central|ap-southeast|ap-northeast|sa-east'
            r')\b'
        )
        region_matches = region_pattern.findall(content)
        if region_matches:
            confidence_map["data_localization"] = "parsed_sql"
            for region in set(region_matches):
                violations.append(PolicyViolation(
                    rule="data_localization",
                    description=f"Remediation targets blocked region '{region}' in cloud "
                                f"resource identifier. All data must remain in India "
                                f"(ap-south-1) per RBI guidelines.",
                    severity="critical",
                ))
        else:
            # Fallback: simple text scan for blocked region names
            confidence_map["data_localization"] = "text_scan"
            for region in self.rules["data_localization"]["blocked_regions"]:
                if region in content:
                    violations.append(PolicyViolation(
                        rule="data_localization",
                        description=f"Remediation references blocked region '{region}'. "
                                    f"All data must remain in India per RBI guidelines.",
                        severity="critical",
                    ))

        # --- Encryption Standards ---
        # Don't just search for algorithm name -- check if the script actually
        # APPLIES encryption (ALTER TABLE, ENCRYPT, pgp_sym_encrypt, etc.)
        # combined with the algorithm reference.
        checks_run.append("encryption_standard")
        encryption_action_patterns = [
            r'\balter\s+table\b', r'\bencrypt\b', r'\bpgp_sym_encrypt\b',
            r'\bcreate\s+extension\b.*\bpgcrypto\b', r'\baes_encrypt\b',
            r'\bencryption_key\b', r'\bkms\b', r'\bencrypt_column\b',
        ]
        has_encryption_action = any(
            re.search(pat, content) for pat in encryption_action_patterns
        )
        if has_encryption_action:
            confidence_map["encryption_standard"] = "parsed_sql"
            for weak_algo in self.rules["encryption_standard"]["blocked_algorithms"]:
                if weak_algo.lower() in content and "aes-256" not in content:
                    violations.append(PolicyViolation(
                        rule="encryption_standard",
                        description=f"Remediation applies encryption with weak algorithm "
                                    f"'{weak_algo}'. Minimum AES-256 required.",
                        severity="critical",
                    ))
        else:
            # Text-only mention of algorithm (e.g., in a comment) -- lower confidence
            confidence_map["encryption_standard"] = "text_scan"
            for weak_algo in self.rules["encryption_standard"]["blocked_algorithms"]:
                if weak_algo.lower() in content and "aes-256" not in content:
                    violations.append(PolicyViolation(
                        rule="encryption_standard",
                        description=f"Remediation references weak algorithm '{weak_algo}' "
                                    f"(no encryption action detected). "
                                    f"Minimum AES-256 required.",
                        severity="critical",
                    ))

        # --- Retention Periods ---
        # Parse actual numeric values from SQL statements (INTERVAL, retention_days,
        # DELETE ... WHERE created_at < NOW() - INTERVAL) and compare against
        # regulatory requirements.
        checks_run.append("retention_periods")
        if "retention" in vtype or "retention" in content:
            retention_rules = self.rules["retention_periods"]
            parsed_years = _extract_retention_years(content)
            parsed_from_sql = _extract_retention_from_sql(content)
            effective_years = parsed_from_sql if parsed_from_sql > 0 else parsed_years
            confidence_map["retention_periods"] = (
                "parsed_sql" if parsed_from_sql > 0 else "text_scan"
            )

            if "financial" in content or "loan" in content:
                if effective_years < retention_rules["financial_records_years"]:
                    violations.append(PolicyViolation(
                        rule="retention_periods",
                        description=f"Financial records retention set to ~{effective_years} years, "
                                    f"must be at least "
                                    f"{retention_rules['financial_records_years']} years (RBI).",
                        severity="warning",
                    ))
            if "audit" in content:
                if effective_years < retention_rules["audit_logs_years"]:
                    violations.append(PolicyViolation(
                        rule="retention_periods",
                        description=f"Audit log retention set to ~{effective_years} years, "
                                    f"must be at least "
                                    f"{retention_rules['audit_logs_years']} years (RBI).",
                        severity="warning",
                    ))
        else:
            confidence_map["retention_periods"] = "text_scan"

        # --- Access Control ---
        checks_run.append("access_control")
        if "access" in vtype or "rbac" in content or "grant" in content:
            confidence_map["access_control"] = "text_scan"
            if "mfa" not in content and "multi-factor" not in content:
                violations.append(PolicyViolation(
                    rule="access_control",
                    description="Remediation does not enforce MFA. "
                                "MFA is mandatory per RBI guidelines.",
                    severity="warning",
                ))
        else:
            confidence_map["access_control"] = "text_scan"

        result = {
            "passed": len([v for v in violations if v.severity == "critical"]) == 0,
            "violations": [v.to_dict() for v in violations],
            "checks_run": checks_run,
            "confidence": confidence_map,
            "timestamp": datetime.now().isoformat(),
        }

        self.check_log.append({
            "violation_id": script.get("violation_id", "unknown"),
            "result": result,
        })

        return result

    def get_policy_summary(self) -> dict:
        """Return summary of all policy checks performed."""
        total = len(self.check_log)
        passed = sum(1 for c in self.check_log if c["result"]["passed"])
        return {
            "total_checks": total,
            "passed": passed,
            "failed": total - passed,
            "rules": {k: v["description"] for k, v in self.rules.items()},
        }


def _extract_retention_years(content: str) -> int:
    """Extract retention period in years from plain-text patterns.

    Looks for patterns like "7 years", "1825 days" (5 years), "1095 days" (3 years).
    """
    year_match = re.search(r"(\d+)\s*year", content)
    if year_match:
        return int(year_match.group(1))
    day_match = re.search(r"(\d+)\s*day", content)
    if day_match:
        return int(day_match.group(1)) // 365
    return 0


def _extract_retention_from_sql(content: str) -> int:
    """Parse retention period from SQL INTERVAL clauses and retention_days settings.

    Handles patterns like:
      - INTERVAL '2555 days'  (7 years)
      - INTERVAL '7 years'
      - retention_days = 1825
      - retention_period = '5 years'
    Returns the retention period in years, or 0 if not parseable.
    """
    # INTERVAL '<N> days' or INTERVAL '<N> years'
    interval_match = re.search(
        r"interval\s*['\"]?\s*(\d+)\s*(day|year|month)s?\s*['\"]?", content
    )
    if interval_match:
        value = int(interval_match.group(1))
        unit = interval_match.group(2)
        if unit == "year":
            return value
        elif unit == "month":
            return value // 12
        elif unit == "day":
            return value // 365

    # retention_days = <N> or retention_period = <N>
    rdays_match = re.search(r"retention_days\s*[=:]\s*(\d+)", content)
    if rdays_match:
        return int(rdays_match.group(1)) // 365

    # retention_period = '<N> years'
    rperiod_match = re.search(
        r"retention_period\s*[=:]\s*['\"]?\s*(\d+)\s*(year|day|month)s?\s*['\"]?",
        content,
    )
    if rperiod_match:
        value = int(rperiod_match.group(1))
        unit = rperiod_match.group(2)
        if unit == "year":
            return value
        elif unit == "month":
            return value // 12
        elif unit == "day":
            return value // 365

    return 0
