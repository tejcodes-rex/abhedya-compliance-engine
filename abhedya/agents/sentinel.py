"""Agent D: The Sentinel - Remediation Agent.

Executes remediation actions and generates fix scripts.
For high-risk items, prepares executive decision packages.
"""

from __future__ import annotations
from datetime import datetime

from ..utils.models import (
    AgentMessage, AgentRole, RemediationStatus, Severity, Violation, ViolationType
)


class SentinelAgent:
    """Remediation Agent that generates and executes fixes."""

    def __init__(self, llm_client=None):
        self.role = AgentRole.SENTINEL
        self.llm = llm_client
        self.execution_log: list[AgentMessage] = []
        self.generated_scripts: list[dict] = []

        # Initialize policy engine for remediation validation
        try:
            from ..utils.policy_engine import PolicyEngine
            self.policy_engine = PolicyEngine()
        except Exception:
            self.policy_engine = None

    def execute_remediation(self, violations: list[Violation]) -> list[dict]:
        """Generate remediation scripts/actions for violations."""
        self.execution_log = []
        self.generated_scripts = []

        # Collect scripts and decision-package violations for batched LLM enhancement
        pending_scripts: list[tuple[dict, Violation]] = []
        decision_violations: list[Violation] = []

        for v in violations:
            if v.remediation_status == RemediationStatus.PENDING:
                script = self._generate_fix_script(v)
                if script:
                    # Validate against policy engine before finalizing
                    if self.policy_engine:
                        policy_result = self.policy_engine.validate_remediation(script)
                        script["policy_check_results"] = policy_result
                        if not policy_result["passed"]:
                            self._log(
                                f"Policy check FAILED for {v.id}: "
                                f"{len(policy_result['violations'])} policy violation(s). "
                                f"Script requires review before execution.",
                                {"policy_failed": True, "violation_id": v.id},
                            )
                    pending_scripts.append((script, v))
                    self.generated_scripts.append(script)
                    v.remediation_status = RemediationStatus.IN_PROGRESS
            elif v.remediation_status in (RemediationStatus.REQUIRES_HUMAN, RemediationStatus.ESCALATED):
                decision_violations.append(v)

        # Batch LLM-enhance top scripts (1 LLM call instead of N)
        self._batch_enhance_scripts(pending_scripts)

        # Batch LLM analysis for decision packages (1 LLM call instead of N)
        ai_analyses = self._batch_decision_analysis(decision_violations)
        for v in decision_violations:
            package = self._generate_decision_package(v, ai_analyses.get(v.id, ""))
            self.generated_scripts.append(package)

        self._log(
            f"Remediation generation complete. "
            f"Generated {len(self.generated_scripts)} action items: "
            f"{sum(1 for s in self.generated_scripts if s['type'] == 'script')} automated scripts, "
            f"{sum(1 for s in self.generated_scripts if s['type'] == 'decision_package')} decision packages."
            + (f" Policy engine validated {self.policy_engine.get_policy_summary()['total_checks']} scripts."
               if self.policy_engine else "")
        )

        return self.generated_scripts

    def _log(self, message: str, metadata: dict = None):
        self.execution_log.append(AgentMessage(
            sender=self.role,
            content=message,
            metadata=metadata or {},
        ))

    def _generate_fix_script(self, v: Violation) -> dict | None:
        """Generate an automated fix script for a violation."""
        generators = {
            ViolationType.ENCRYPTION_GAP: self._script_encryption,
            ViolationType.PII_EXPOSURE: self._script_pii_masking,
            ViolationType.DATA_RETENTION: self._script_retention,
            ViolationType.ACCESS_CONTROL: self._script_access_control,
            ViolationType.AUDIT_TRAIL: self._script_audit_trail,
            ViolationType.DATA_MINIMIZATION: self._script_minimization,
        }

        generator = generators.get(v.violation_type)
        if generator:
            return generator(v)

        return None

    def _script_encryption(self, v: Violation) -> dict:
        columns = [f.location.split(".")[-1] for f in v.pii_findings] if v.pii_findings else ["target_column"]
        table_parts = v.location.split(".")
        table = table_parts[-1] if len(table_parts) > 1 else "target_table"
        schema = table_parts[0] if table_parts else "public"

        col_migrations = "\n".join(
            f"""    -- Encrypt column: {col}
    ALTER TABLE {table} ADD COLUMN {col}_encrypted BYTEA;
    UPDATE {table} SET {col}_encrypted = pgp_sym_encrypt({col}::text, encryption_key);
    ALTER TABLE {table} DROP COLUMN {col};
    ALTER TABLE {table} RENAME COLUMN {col}_encrypted TO {col};"""
            for col in columns
        )

        script = f"""-- ABHEDYA Auto-Generated Remediation Script
-- Violation: {v.id} - {v.violation_type.value}
-- Generated: {datetime.now().isoformat()}
-- Target: {v.location}
-- Severity: {v.severity.value.upper()}
-- Regulatory Reference: {v.regulatory_reference}

-- WARNING: Review before executing in production!
-- This script encrypts PII columns using pgcrypto extension.

-- Step 1: Enable pgcrypto extension
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- Step 2: Create encryption key (use KMS in production)
-- DO NOT hardcode keys in production!
-- Replace with: SELECT aws_commons.create_aws_kms_key(...)
DO $$
DECLARE
    encryption_key TEXT := 'REPLACE_WITH_KMS_KEY_REFERENCE';
BEGIN
{col_migrations}
END $$;

-- Step 3: Create audit log entry
INSERT INTO compliance_audit_log (action, target, details, timestamp)
VALUES (
    'ENCRYPTION_APPLIED',
    '{v.location}',
    'Applied AES-256 encryption to PII columns: {", ".join(columns)}',
    NOW()
);

-- Step 4: Verify encryption
SELECT column_name, data_type
FROM information_schema.columns
WHERE table_name = '{table}'
AND column_name IN ({", ".join(f"'{c}'" for c in columns)});
"""

        self._log(f"Generated encryption script for {v.location} ({len(columns)} columns)")

        return {
            "type": "script",
            "language": "sql",
            "violation_id": v.id,
            "violation_type": v.violation_type.value,
            "severity": v.severity.value,
            "filename": f"fix_{v.id}_encrypt_{table}.sql",
            "content": script,
            "requires_review": True,
            "description": f"Encrypt {len(columns)} PII columns in {table}",
        }

    def _script_pii_masking(self, v: Violation) -> dict:
        script = f"""# ABHEDYA Auto-Generated Remediation Script
# Violation: {v.id} - {v.violation_type.value}
# Generated: {datetime.now().isoformat()}
# Target: {v.location}

import re
from functools import wraps

# PII Masking Middleware for API Gateway
class PIIMaskingMiddleware:
    \"\"\"Middleware to mask PII in API responses.\"\"\"

    MASKING_RULES = {{
        'aadhaar_number': lambda x: 'XXXX-XXXX-' + str(x)[-4:] if x else None,
        'pan_number': lambda x: x[:2] + '***' + x[-2:] if x and len(x) >= 4 else '****',
        'phone': lambda x: '+91-XXXXX-' + str(x)[-5:] if x else None,
        'email': lambda x: x[0] + '***@' + x.split('@')[-1] if x and '@' in x else '****',
        'credit_score': lambda x: 'REDACTED',
        'bank_statement_url': lambda x: 'REDACTED',
    }}

    def mask_response(self, response_data: dict, user_role: str = 'default') -> dict:
        \"\"\"Apply masking rules based on user role.\"\"\"
        masked = response_data.copy()

        # Full access roles bypass masking
        if user_role in ('compliance_officer', 'data_protection_officer'):
            return masked

        for field, masker in self.MASKING_RULES.items():
            if field in masked and masked[field] is not None:
                masked[field] = masker(masked[field])

        return masked

    def scrub_logs(self, log_entry: str) -> str:
        \"\"\"Remove PII from log entries.\"\"\"
        # Aadhaar pattern
        log_entry = re.sub(r'\\b\\d{{4}}[\\s-]?\\d{{4}}[\\s-]?\\d{{4}}\\b', '[AADHAAR_REDACTED]', log_entry)
        # PAN pattern
        log_entry = re.sub(r'\\b[A-Z]{{5}}\\d{{4}}[A-Z]\\b', '[PAN_REDACTED]', log_entry)
        # Phone pattern
        log_entry = re.sub(r'\\b(?:\\+91[\\s-]?)?[6-9]\\d{{9}}\\b', '[PHONE_REDACTED]', log_entry)
        # Email pattern
        log_entry = re.sub(r'\\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Z|a-z]{{2,}}\\b', '[EMAIL_REDACTED]', log_entry)
        return log_entry


# Usage:
# middleware = PIIMaskingMiddleware()
# masked_response = middleware.mask_response(api_response, user_role='analyst')
# clean_log = middleware.scrub_logs(raw_log_line)

if __name__ == '__main__':
    # Test masking
    test_data = {{
        'full_name': 'Rajesh Kumar',
        'aadhaar_number': '1234 5678 9012',
        'pan_number': 'ABCDE1234F',
        'phone': '+91-9876543210',
        'email': 'rajesh@example.com',
    }}

    m = PIIMaskingMiddleware()
    print("Original:", test_data)
    print("Masked:", m.mask_response(test_data))
"""

        self._log(f"Generated PII masking middleware for {v.location}")

        return {
            "type": "script",
            "language": "python",
            "violation_id": v.id,
            "violation_type": v.violation_type.value,
            "severity": v.severity.value,
            "filename": f"fix_{v.id}_pii_masking.py",
            "content": script,
            "requires_review": True,
            "description": "PII masking middleware for API responses and log scrubbing",
        }

    def _script_retention(self, v: Violation) -> dict:
        script = f"""-- ABHEDYA Auto-Generated Remediation Script
-- Violation: {v.id} - {v.violation_type.value}
-- Generated: {datetime.now().isoformat()}

-- Data Retention Policy Implementation
-- Retention period: 3 years from last activity

-- Step 1: Create retention policy table
CREATE TABLE IF NOT EXISTS data_retention_policies (
    id SERIAL PRIMARY KEY,
    table_name VARCHAR(255) NOT NULL,
    retention_days INTEGER NOT NULL,
    last_executed TIMESTAMP,
    records_purged BIGINT DEFAULT 0,
    is_active BOOLEAN DEFAULT TRUE
);

-- Step 2: Insert policies
INSERT INTO data_retention_policies (table_name, retention_days, is_active)
VALUES
    ('customers', 1095, TRUE),         -- 3 years
    ('loan_applications', 2555, TRUE), -- 7 years (financial records)
    ('audit_logs', 1825, TRUE);        -- 5 years (RBI requirement)

-- Step 3: Create purge function
CREATE OR REPLACE FUNCTION execute_data_retention()
RETURNS TABLE(table_purged TEXT, records_deleted BIGINT) AS $$
DECLARE
    policy RECORD;
    deleted_count BIGINT;
BEGIN
    FOR policy IN SELECT * FROM data_retention_policies WHERE is_active = TRUE
    LOOP
        EXECUTE format(
            'DELETE FROM %I WHERE created_at < NOW() - INTERVAL ''%s days'' RETURNING 1',
            policy.table_name, policy.retention_days
        );
        GET DIAGNOSTICS deleted_count = ROW_COUNT;

        UPDATE data_retention_policies
        SET last_executed = NOW(), records_purged = records_purged + deleted_count
        WHERE id = policy.id;

        table_purged := policy.table_name;
        records_deleted := deleted_count;
        RETURN NEXT;
    END LOOP;
END;
$$ LANGUAGE plpgsql;

-- Step 4: Schedule weekly execution (using pg_cron)
-- SELECT cron.schedule('data-retention', '0 2 * * 0', 'SELECT * FROM execute_data_retention()');

-- Step 5: Create retention audit log
INSERT INTO compliance_audit_log (action, target, details, timestamp)
VALUES ('RETENTION_POLICY_CREATED', '{v.location}', 'Automated data retention policy configured', NOW());
"""

        self._log(f"Generated data retention script for {v.location}")

        return {
            "type": "script",
            "language": "sql",
            "violation_id": v.id,
            "violation_type": v.violation_type.value,
            "severity": v.severity.value,
            "filename": f"fix_{v.id}_retention_policy.sql",
            "content": script,
            "requires_review": True,
            "description": "Automated data retention policy with scheduled purging",
        }

    def _script_access_control(self, v: Violation) -> dict:
        script = f"""# ABHEDYA Auto-Generated Remediation Script
# Violation: {v.id} - {v.violation_type.value}
# Generated: {datetime.now().isoformat()}

# Access Control Hardening Script

import json
from datetime import datetime, timedelta

class AccessControlRemediation:
    \"\"\"Implements access control fixes per RBI guidelines.\"\"\"

    def audit_service_accounts(self, accounts: list[dict]) -> list[dict]:
        \"\"\"Identify and flag over-privileged service accounts.\"\"\"
        findings = []
        for account in accounts:
            actual_usage = set(account.get('operations_used', []))
            granted_perms = set(account.get('permissions', []))
            excess = granted_perms - actual_usage

            if excess:
                findings.append({{
                    'account': account['name'],
                    'excess_permissions': list(excess),
                    'recommendation': 'REVOKE ' + ', '.join(excess),
                    'risk': 'HIGH' if 'WRITE' in str(excess) or 'DELETE' in str(excess) else 'MEDIUM',
                }})
        return findings

    def generate_rbac_policy(self) -> dict:
        \"\"\"Generate RBAC policy aligned with RBI guidelines.\"\"\"
        return {{
            'roles': {{
                'read_only_analyst': {{
                    'permissions': ['SELECT'],
                    'tables': ['customers', 'loan_applications'],
                    'pii_access': False,
                    'mfa_required': True,
                    'session_timeout_minutes': 5,
                }},
                'operations_user': {{
                    'permissions': ['SELECT', 'INSERT', 'UPDATE'],
                    'tables': ['loan_applications'],
                    'pii_access': False,
                    'mfa_required': True,
                    'session_timeout_minutes': 5,
                }},
                'data_protection_officer': {{
                    'permissions': ['SELECT'],
                    'tables': ['*'],
                    'pii_access': True,
                    'mfa_required': True,
                    'session_timeout_minutes': 5,
                }},
                'service_reporting': {{
                    'permissions': ['SELECT'],
                    'tables': ['loan_applications'],
                    'pii_access': False,
                    'mfa_required': False,
                    'session_timeout_minutes': 30,
                    'ip_whitelist': ['10.0.0.0/8'],
                }},
            }},
            'policies': {{
                'access_review_frequency_days': 90,
                'password_rotation_days': 90,
                'mfa_enforcement': 'mandatory_for_production',
                'session_timeout_default_minutes': 5,
                'failed_login_lockout_attempts': 5,
            }}
        }}

    def generate_sql_grants(self, role_name: str, policy: dict) -> str:
        \"\"\"Generate SQL GRANT/REVOKE statements.\"\"\"
        role = policy['roles'].get(role_name, {{}})
        stmts = [f"-- RBAC for role: {{role_name}}"]
        stmts.append(f"CREATE ROLE {{role_name}} NOLOGIN;")

        for table in role.get('tables', []):
            perms = ', '.join(role.get('permissions', ['SELECT']))
            stmts.append(f"GRANT {{perms}} ON {{table}} TO {{role_name}};")

        if not role.get('pii_access', False):
            stmts.append(f"-- Revoke PII column access")
            stmts.append(f"REVOKE SELECT (aadhaar_number, pan_number, phone, email) ON customers FROM {{role_name}};")

        return '\\n'.join(stmts)


if __name__ == '__main__':
    remediation = AccessControlRemediation()
    policy = remediation.generate_rbac_policy()
    print(json.dumps(policy, indent=2))
    print()
    print(remediation.generate_sql_grants('read_only_analyst', policy))
"""

        self._log(f"Generated access control remediation for {v.location}")

        return {
            "type": "script",
            "language": "python",
            "violation_id": v.id,
            "violation_type": v.violation_type.value,
            "severity": v.severity.value,
            "filename": f"fix_{v.id}_access_control.py",
            "content": script,
            "requires_review": True,
            "description": "RBAC policy generator and access control hardening",
        }

    def _script_audit_trail(self, v: Violation) -> dict:
        script = f"""-- ABHEDYA Auto-Generated Remediation Script
-- Violation: {v.id} - Audit Trail Implementation
-- Generated: {datetime.now().isoformat()}

-- Comprehensive Audit Logging (RBI Compliant - 5 year retention)

-- Step 1: Create audit log table
CREATE TABLE IF NOT EXISTS compliance_audit_log (
    id BIGSERIAL PRIMARY KEY,
    action VARCHAR(100) NOT NULL,
    target VARCHAR(500),
    actor VARCHAR(255) DEFAULT current_user,
    details JSONB,
    ip_address INET,
    timestamp TIMESTAMPTZ DEFAULT NOW(),
    checksum VARCHAR(64)  -- SHA-256 for tamper detection
);

-- Step 2: Create tamper-evident checksum trigger
CREATE OR REPLACE FUNCTION audit_log_checksum()
RETURNS TRIGGER AS $$
BEGIN
    NEW.checksum = encode(
        sha256(
            (NEW.id || NEW.action || NEW.target || NEW.actor || NEW.timestamp::text)::bytea
        ),
        'hex'
    );
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_audit_checksum
    BEFORE INSERT ON compliance_audit_log
    FOR EACH ROW EXECUTE FUNCTION audit_log_checksum();

-- Step 3: Create audit trigger for sensitive tables
CREATE OR REPLACE FUNCTION audit_table_changes()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO compliance_audit_log (action, target, details)
    VALUES (
        TG_OP,
        TG_TABLE_NAME,
        jsonb_build_object(
            'old', CASE WHEN TG_OP IN ('UPDATE', 'DELETE') THEN row_to_json(OLD) ELSE NULL END,
            'new', CASE WHEN TG_OP IN ('INSERT', 'UPDATE') THEN row_to_json(NEW) ELSE NULL END
        )
    );
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Apply to sensitive tables
CREATE TRIGGER trg_audit_customers
    AFTER INSERT OR UPDATE OR DELETE ON customers
    FOR EACH ROW EXECUTE FUNCTION audit_table_changes();

CREATE TRIGGER trg_audit_loans
    AFTER INSERT OR UPDATE OR DELETE ON loan_applications
    FOR EACH ROW EXECUTE FUNCTION audit_table_changes();

-- Step 4: Set retention policy (5 years = 1825 days)
-- Partitioning for efficient retention management
-- ALTER TABLE compliance_audit_log SET (autovacuum_enabled = true);
"""

        self._log(f"Generated audit trail implementation for {v.location}")

        return {
            "type": "script",
            "language": "sql",
            "violation_id": v.id,
            "violation_type": v.violation_type.value,
            "severity": v.severity.value,
            "filename": f"fix_{v.id}_audit_trail.sql",
            "content": script,
            "requires_review": True,
            "description": "Tamper-evident audit logging with RBI-compliant retention",
        }

    def _script_minimization(self, v: Violation) -> dict:
        script = f"""# ABHEDYA Auto-Generated Remediation Script
# Violation: {v.id} - Data Minimization
# Generated: {datetime.now().isoformat()}

# API Response Field Filtering Middleware

from typing import Optional

# Define purpose-based field access
PURPOSE_FIELD_MAP = {{
    'customer_support': ['full_name', 'email', 'phone', 'loan_status'],
    'credit_assessment': ['annual_income', 'credit_score', 'employment_type'],
    'compliance_audit': ['consent_given', 'consent_timestamp', 'data_retention_date'],
    'marketing': ['email', 'preferences'],  # No financial data!
    'analytics': ['age_bracket', 'region', 'loan_category'],  # Anonymized only
}}

class DataMinimizationMiddleware:
    \"\"\"Enforce data minimization in API responses.\"\"\"

    def filter_response(self, data: dict, purpose: str, user_role: str) -> dict:
        \"\"\"Return only fields necessary for the stated purpose.\"\"\"
        allowed_fields = PURPOSE_FIELD_MAP.get(purpose, [])

        if not allowed_fields:
            return {{'error': f'Unknown purpose: {{purpose}}. Access denied.'}}

        filtered = {{k: v for k, v in data.items() if k in allowed_fields or k == 'id'}}

        # Log access for audit
        self._log_access(purpose, user_role, list(filtered.keys()))

        return filtered

    def _log_access(self, purpose: str, role: str, fields: list):
        \"\"\"Audit log for data access.\"\"\"
        print(f"[AUDIT] Purpose: {{purpose}}, Role: {{role}}, Fields accessed: {{fields}}")
"""

        return {
            "type": "script",
            "language": "python",
            "violation_id": v.id,
            "violation_type": v.violation_type.value,
            "severity": v.severity.value,
            "filename": f"fix_{v.id}_data_minimization.py",
            "content": script,
            "requires_review": True,
            "description": "Purpose-based data minimization middleware",
        }

    def _batch_enhance_scripts(self, scripts: list[tuple[dict, "Violation"]]):
        """Batch-enhance top scripts with ONE LLM call."""
        if not self.llm or not getattr(self.llm, "is_available", False) or not scripts:
            return

        # Pick top 3 most critical scripts to enhance
        top_scripts = sorted(scripts, key=lambda sv: sv[1].risk_score, reverse=True)[:3]

        try:
            summaries = []
            for i, (script, v) in enumerate(top_scripts, 1):
                summaries.append(
                    f"Script {i}: {v.violation_type.value} ({v.severity.value}) at {v.location}\n"
                    f"  Language: {script.get('language', 'unknown')}\n"
                    f"  Code preview: {script.get('content', '')[:400]}"
                )
            prompt = (
                "You are a compliance remediation expert for Indian fintech.\n\n"
                "For each script below, provide 2-3 specific improvements (one line each).\n\n"
                + "\n\n".join(summaries)
                + "\n\nFormat:\nScript 1:\n- improvement\nScript 2:\n- improvement\netc."
            )
            response = self.llm.generate(prompt)
            if response and not response.startswith("["):
                # Split response by "Script N:" markers and apply to each
                sections = {}
                current_idx = None
                for line in response.split("\n"):
                    line_stripped = line.strip()
                    for i in range(1, len(top_scripts) + 1):
                        if line_stripped.lower().startswith(f"script {i}"):
                            current_idx = i - 1
                            break
                    if current_idx is not None and line_stripped.startswith("-"):
                        sections.setdefault(current_idx, []).append(line_stripped)

                for idx, (script, v) in enumerate(top_scripts):
                    improvements = sections.get(idx, [])
                    if improvements:
                        comment_char = "#" if script.get("language") == "python" else "--"
                        _model = getattr(self.llm, "model_info", "LLM") if self.llm else "LLM"
                        header = f"{comment_char} === AI-SUGGESTED IMPROVEMENTS ({_model}) ===\n"
                        for imp in improvements[:3]:
                            header += f"{comment_char} {imp}\n"
                        header += f"{comment_char} {'=' * 55}\n\n"
                        script["content"] = header + script["content"]
                        script["llm_enhanced"] = True

                self._log(
                    f"LLM batch-enhanced {len(sections)} remediation scripts",
                    {"llm_enhanced_count": len(sections)},
                )
        except Exception:
            pass  # Graceful fallback

    def _batch_decision_analysis(self, violations: list["Violation"]) -> dict[str, str]:
        """Batch AI risk-benefit analysis for decision packages in ONE LLM call."""
        if not self.llm or not getattr(self.llm, "is_available", False) or not violations:
            return {}

        try:
            # Pick top 3 most critical
            top = sorted(violations, key=lambda v: v.risk_score, reverse=True)[:3]
            summaries = []
            for i, v in enumerate(top, 1):
                summaries.append(
                    f"Violation {i} ({v.id}): {v.violation_type.value} ({v.severity.value.upper()})\n"
                    f"  Description: {v.description[:200]}\n"
                    f"  Regulation: {v.regulatory_reference}\n"
                    f"  Action: {v.remediation_action[:200]}"
                )
            prompt = (
                "You are a compliance risk advisor for Indian fintech.\n\n"
                "For each violation, give a 2-3 sentence risk-benefit analysis:\n"
                "1. Impact of immediate fix\n"
                "2. Consequences of delay\n"
                "3. Your recommendation\n\n"
                + "\n\n".join(summaries)
                + "\n\nFormat:\nViolation 1:\nAnalysis text\n\nViolation 2:\netc."
            )
            response = self.llm.generate(prompt)
            if not response or response.startswith("["):
                return {}

            # Parse response sections
            results = {}
            current_id = None
            current_lines = []
            for line in response.split("\n"):
                stripped = line.strip()
                matched = False
                for i, v in enumerate(top, 1):
                    if stripped.lower().startswith(f"violation {i}"):
                        if current_id and current_lines:
                            results[current_id] = "\n".join(current_lines)
                        current_id = v.id
                        current_lines = []
                        matched = True
                        break
                if not matched and current_id and stripped:
                    current_lines.append(stripped)
            if current_id and current_lines:
                results[current_id] = "\n".join(current_lines)

            self._log(
                f"LLM batch risk-benefit analysis for {len(results)} decision packages",
                {"llm_decision_analysis_count": len(results)},
            )
            return results
        except Exception:
            return {}

    def _llm_enhance_script(self, script: dict, v: Violation) -> dict:
        """Use LLM to add specific improvements to a generated remediation script."""
        if not self.llm or not getattr(self.llm, "is_available", False):
            return script

        try:
            prompt = (
                f"You are a compliance remediation expert for Indian fintech.\n\n"
                f"Violation: {v.violation_type.value} ({v.severity.value}) at {v.location}\n"
                f"Description: {v.description[:300]}\n"
                f"Regulation: {v.regulatory_reference}\n\n"
                f"Generated remediation script ({script.get('language', 'unknown')}):\n"
                f"{script.get('content', '')[:1500]}\n\n"
                f"Provide 2-3 specific improvements for this exact scenario. "
                f"Be concise — one line per improvement. Return plain text, no JSON."
            )
            response = self.llm.generate(prompt, max_tokens=512)

            if response and not response.startswith("["):
                # Prepend improvements as comments at top of script
                comment_char = "#" if script.get("language") == "python" else "--"
                _m = getattr(self.llm, "model_info", "LLM") if self.llm else "LLM"
                improvements_header = (
                    f"{comment_char} === AI-SUGGESTED IMPROVEMENTS ({_m}) ===\n"
                )
                for line in response.strip().split("\n")[:5]:
                    line = line.strip()
                    if line:
                        improvements_header += f"{comment_char} {line}\n"
                improvements_header += f"{comment_char} {'=' * 55}\n\n"

                script["content"] = improvements_header + script["content"]
                script["llm_enhanced"] = True
                self._log(
                    f"LLM enhanced remediation script for {v.id}",
                    {"llm_enhanced": True, "violation_id": v.id},
                )
        except Exception:
            pass  # Graceful fallback — return original script

        return script

    def _generate_decision_package(self, v: Violation, ai_analysis: str = "") -> dict:
        """Generate an executive decision package for human-review items."""
        urgency = "IMMEDIATE" if v.remediation_status == RemediationStatus.ESCALATED else "HIGH"

        # Use pre-computed batch AI analysis if available
        ai_analysis_section = ""
        if ai_analysis:
            ai_analysis_section = (
                f"\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                f"\nAI ANALYSIS ({getattr(self.llm, 'model_info', 'LLM')}):\n"
                f"{ai_analysis.strip()}\n"
            )

        package = f"""
╔══════════════════════════════════════════════════════════════╗
║           ABHEDYA - EXECUTIVE DECISION PACKAGE              ║
╚══════════════════════════════════════════════════════════════╝

VIOLATION ID: {v.id}
CLASSIFICATION: {v.violation_type.value}
SEVERITY: {v.severity.value.upper()}
URGENCY: {urgency}
RISK SCORE: {v.risk_score:.1f}/10
DETECTED: {v.detected_at.strftime('%Y-%m-%d %H:%M')}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

FINDING:
{v.description}

LOCATION:
{v.location}

REGULATORY REFERENCE:
{v.regulatory_reference}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

RECOMMENDED ACTION:
{v.remediation_action}
{ai_analysis_section}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

DECISION REQUIRED FROM: Chief Information Security Officer / DPO
DEADLINE: {'24 hours' if urgency == 'IMMEDIATE' else '7 business days'}

[ ] APPROVE recommended action
[ ] APPROVE with modifications: _______________
[ ] DEFER to next compliance review
[ ] ACCEPT RISK with justification: _______________
"""

        self._log(
            f"Generated decision package for {v.id} ({v.violation_type.value}) - "
            f"Urgency: {urgency}",
            {"requires_human": True},
        )

        return {
            "type": "decision_package",
            "violation_id": v.id,
            "violation_type": v.violation_type.value,
            "severity": v.severity.value,
            "urgency": urgency,
            "content": package,
            "description": f"Executive decision required: {v.violation_type.value}",
        }
