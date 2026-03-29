export interface PIIFinding {
  location: string;
  pii_type: string;
  context: string;
  is_protected: boolean;
  encryption_status: string;
}

export interface Violation {
  id: string;
  violation_type: string;
  severity: "critical" | "high" | "medium" | "low" | "info";
  description: string;
  location: string;
  detected_by: string;
  regulatory_reference: string;
  risk_score: number;
  remediation_status: string;
  remediation_action: string;
  pii_findings_count: number;
  confidence: number;
  escalation_target: string;
  needs_verification: boolean;
}

export interface RemediationScript {
  type: "script" | "decision_package";
  language?: string;
  violation_id: string;
  violation_type: string;
  severity: string;
  filename?: string;
  content: string;
  requires_review?: boolean;
  description: string;
  urgency?: string;
  policy_check_results?: {
    passed: boolean;
    violations: Array<{ rule: string; description: string; severity: string }>;
    checks_run: string[];
  };
}

export interface PhaseLogEntry {
  phase: string;
  message: string;
  timestamp: string;
  data: Record<string, unknown>;
}

export interface RiskSummary {
  total_violations: number;
  critical: number;
  high: number;
  medium: number;
  auto_fixable: number;
  requires_human: number;
  scan_duration_seconds: number;
  // Penalty exposure: max single penalty and cumulative worst-case
  max_single_penalty_crore: number;
  cumulative_penalty_exposure_crore: number;
  // Time comparison: manual effort vs automated scan duration
  manual_audit_hours: number;
  automated_scan_minutes: number;
  time_comparison: string;
  annual_savings_lakhs: number;
  risk_reduction_percent: number;
  analysis_confidence: number;
  escalated_count: number;
  needs_verification_count: number;
}

export interface AgentDeliberation {
  sender: string;
  content: string;
  timestamp: string;
  metadata: Record<string, unknown>;
}

export interface ScanReport {
  compliance_score: number;
  violations: Violation[];
  recommendations: string[];
  remediation_scripts: RemediationScript[];
  risk_summary: RiskSummary;
  agent_deliberations: AgentDeliberation[];
  phase_log: PhaseLogEntry[];
}

export interface PIIScanResult {
  findings: PIIFinding[];
  total: number;
}

export interface RegulatoryResult {
  text: string;
  source: string;
  relevance: number;
}
