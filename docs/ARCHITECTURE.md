# ABHEDYA — System Architecture

## Overview

ABHEDYA (Autonomous Building Health Engineering through Data Yielding Agents) is a sovereign multi-agent compliance system for Indian fintech. Four specialized AI agents collaborate through a LangGraph-orchestrated workflow with conditional routing, feedback loops, and tamper-evident audit trails.

## System Diagram

```
                    ┌─────────────────────────────────────────────────┐
                    │              LangGraph Orchestrator              │
                    │         (Conditional Edges + Feedback)           │
                    └───────┬─────────────────────────────────────────┘
                            │
                    ┌───────▼───────┐
                    │    SCOUT      │  Legal Intelligence Agent
                    │  (Agent A)    │  RAG over DPDP Act, RBI, SEBI
                    │  ChromaDB     │  → Regulatory context + technical controls
                    └───────┬───────┘
                            │
                    ┌───────▼───────┐
                    │    WRAITH     │  Adversarial Auditor Agent
                    │  (Agent B)    │  NER-based PII detection (Aadhaar, PAN, etc.)
                    │  Regex + Cfg  │  → Violations with confidence scores
                    └───────┬───────┘
                            │
                    ┌───────▼───────┐
                    │  STRATEGIST   │  Reasoning Engine
                    │  (Agent C)    │  Risk calculus + conflict resolution
                    │  LLM-enhanced │  → Prioritized remediations + escalations
                    └───────┬───────┘
                            │
               ┌────────────┼────────────┐
               │            │            │
        [confidence≥0.7]  [<0.7]   [escalated]
               │            │            │
               │    ┌───────▼──────┐  ┌──▼──────────┐
               │    │  SCOUT       │  │ ESCALATION   │
               │    │  (feedback)  │  │ NODE         │
               │    │  Re-analyze  │  │ DPO/CISO/    │
               │    └──────┬───────┘  │ Legal        │
               │           │          └──────┬───────┘
               │           └──→ WRAITH ──→   │
               │                STRATEGIST ──┘
               │                             │
               └──────────┬──────────────────┘
                          │
                  ┌───────▼───────┐
                  │   SENTINEL    │  Remediation Agent
                  │  (Agent D)    │  Auto-generates SQL/Python scripts
                  │  PolicyEngine │  Policy validation before output
                  └───────┬───────┘
                          │
                      ┌───▼───┐
                      │  END  │  ComplianceReport + Audit Trail
                      └───────┘
```

## Agent Roles & Communication

| Agent | Role | Input | Output |
|-------|------|-------|--------|
| **Scout** | Legal Intelligence | Infrastructure config, regulations | Regulatory findings, technical controls |
| **Wraith** | Adversarial Auditor | Infrastructure JSON | Violations with confidence scores |
| **Strategist** | Reasoning Engine | Violations + Scout context | Prioritized violations, escalations, confidence |
| **Sentinel** | Remediation Agent | Analyzed violations | Fix scripts, decision packages |

Agents communicate through **shared LangGraph state** — each node reads upstream results and writes its own analysis. The Strategist's confidence score determines routing.

## Confidence Scoring & Escalation

| Detection Method | Confidence | Example |
|-----------------|-----------|---------|
| PII regex exact match | 0.95 | Aadhaar pattern in DB column |
| JSON issues field | 0.85 | Explicit issue in infrastructure config |
| Missing config inference | 0.90 | No encryption on PII table |
| Ambiguous/edge case | 0.60 | Network-level findings |

**Escalation triggers:**
- Confidence < 0.7 + Critical severity → DPO review
- Cross-border active violation → CISO immediate notification
- Conflicting regulations → Legal team
- Confidence < 0.5 → `needs_verification` flag, no auto-remediation

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Orchestration | LangGraph (StateGraph with conditional edges) |
| Backend API | FastAPI (Python) |
| LLM Integration | Google Gemini / Ollama (auto-detect, optional) |
| RAG | ChromaDB + sentence-transformers |
| Frontend | Next.js 16, React 19, TypeScript, Tailwind CSS |
| Audit Trail | SHA-256 chain hashing (tamper-evident) |
| Policy Engine | Rule-based validation (data localization, encryption, retention) |

## Domain Edge Cases Handled

1. **Consent retroactivity**: Pre-2023 legacy data — DPDP doesn't apply retroactively to collection, but ongoing processing needs consent
2. **RBI vs DPDP conflict**: 7-year financial retention vs purpose-met deletion — column-level policies
3. **PII in ML training**: Aadhaar as ML feature = ongoing processing requiring consent — pipeline anonymization
4. **Shadow AI classification**: Non-PII code usage (e.g., Copilot on infra code) → reduced severity but still flagged
