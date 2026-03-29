"""Core data models for ABHEDYA system."""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class ViolationType(str, Enum):
    PII_EXPOSURE = "PII Exposure"
    DATA_RETENTION = "Data Retention Violation"
    CONSENT_MISSING = "Missing Consent Records"
    ACCESS_CONTROL = "Access Control Breach"
    SHADOW_AI = "Shadow AI Data Leak"
    ENCRYPTION_GAP = "Encryption Gap"
    AUDIT_TRAIL = "Missing Audit Trail"
    CROSS_BORDER = "Cross-Border Data Transfer"
    DATA_MINIMIZATION = "Data Minimization Violation"
    PURPOSE_LIMITATION = "Purpose Limitation Breach"


class AgentRole(str, Enum):
    SCOUT = "Scout"
    WRAITH = "Wraith"
    STRATEGIST = "Strategist"
    SENTINEL = "Sentinel"


class RemediationStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    ESCALATED = "escalated"
    REQUIRES_HUMAN = "requires_human"


@dataclass
class RegulatoryRequirement:
    regulation: str
    section: str
    requirement_text: str
    technical_controls: list[str]
    penalty_info: str = ""


@dataclass
class PIIFinding:
    location: str  # e.g., "database.users.phone_number", "api/v1/users response"
    pii_type: str  # e.g., "Aadhaar", "Phone", "Email", "PAN"
    context: str  # where/how it was found
    is_protected: bool = False
    encryption_status: str = "unknown"


@dataclass
class Violation:
    id: str
    violation_type: ViolationType
    severity: Severity
    description: str
    location: str
    detected_by: AgentRole
    detected_at: datetime = field(default_factory=datetime.now)
    regulatory_reference: str = ""
    pii_findings: list[PIIFinding] = field(default_factory=list)
    remediation_status: RemediationStatus = RemediationStatus.PENDING
    remediation_action: str = ""
    risk_score: float = 0.0
    confidence: float = 0.0
    escalation_target: str = ""
    needs_verification: bool = False


@dataclass
class AgentMessage:
    sender: AgentRole
    content: str
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: dict = field(default_factory=dict)


@dataclass
class ComplianceReport:
    generated_at: datetime
    overall_score: float  # 0-100
    violations: list[Violation]
    agent_deliberations: list[AgentMessage]
    recommendations: list[str]
    risk_summary: dict = field(default_factory=dict)


@dataclass
class InfrastructureAsset:
    name: str
    asset_type: str  # "database", "api", "service", "storage"
    description: str
    data_classification: str = "unknown"
    pii_fields: list[str] = field(default_factory=list)
    encryption_enabled: bool = False
    access_controls: list[str] = field(default_factory=list)
    last_audit: Optional[datetime] = None
    metadata: dict = field(default_factory=dict)
