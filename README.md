# ABHEDYA

**Sovereign Multi-Agent Compliance Engine for Indian Fintech**

ET Gen AI Hackathon 2026 | Track 5: Domain-Specialized AI Agents with Compliance Guardrails

---

## Problem

Indian fintech companies face a compliance minefield: **DPDP Act 2023** (penalties up to Rs. 250 crore), **RBI IT Governance** (license suspension risk), **SEBI regulations**, and **data localization mandates** — all with conflicting requirements.

The core challenge: these regulations actively *conflict* with each other. RBI mandates 7-year financial record retention. DPDP Act requires deletion when consent is withdrawn. No single rule engine can handle this — it requires *reasoning*.

Manual compliance audits take 40+ hours per quarter, cost Rs. 1.2L+ in consultant fees, and still miss edge cases that result in regulatory penalties.

## Solution

ABHEDYA (Sanskrit: *impenetrable*) is a multi-agent AI system that autonomously scans fintech infrastructure, detects compliance violations, resolves regulatory conflicts through LLM-powered reasoning, and generates executable remediation — all backed by a tamper-evident audit trail.

**13 autonomous steps. 4 specialized agents. Zero human intervention.**

## Architecture

```
                    +------------------+
                    |   ORCHESTRATOR   |
                    |   (LangGraph)    |
                    +--------+---------+
                             |
              +--------------+--------------+
              |              |              |
     +--------v---+  +------v------+       |
     |   SCOUT    |  |   WRAITH    |       |
     |  Legal     |  | Adversarial |       |
     |  Intel     |  |  Auditor    |       |
     +--------+---+  +------+------+       |
              |              |              |
              +--------------+              |
                      |                     |
              +-------v--------+            |
              |  STRATEGIST    |            |
              |  Reasoning     |<-----------+
              |  Engine        |  (feedback loop)
              +-------+--------+
                      |
              +-------v--------+
              |   SENTINEL     |
              |  Remediation   |
              |  Agent         |
              +----------------+
```

### Agent Roles

| Agent | Role | Key Capability |
|-------|------|---------------|
| **Scout** | Regulatory Intelligence | ChromaDB RAG over DPDP Act, RBI, SEBI regulations. Maps violations to specific sections with penalty exposure. |
| **Wraith** | Adversarial Auditor | Scans databases, APIs, storage for PII exposure, encryption gaps, shadow AI usage. 10 violation categories. |
| **Strategist** | Reasoning Engine | LLM-powered conflict resolution, edge case detection, risk prioritization. Variable confidence scoring. |
| **Sentinel** | Remediation Agent | Generates executable SQL/Python fix scripts. Validates against policy engine. Creates executive decision packages. |

### Orchestration

LangGraph with three routing paths:

1. **Happy path**: High confidence (>= 0.7) — direct to remediation
2. **Feedback loop**: Low confidence — Scout deep-analyzes, Strategist re-evaluates (max 2 iterations)
3. **Escalation path**: Critical violations — routed to DPO/CISO with decision packages

## Features

- **LangGraph orchestration** with conditional edges and feedback loops
- **RAG pipeline** over Indian regulatory texts (ChromaDB vector store)
- **LLM-enhanced analysis** with Groq Llama 3.3 70B (zero-cost, sub-second latency)
- **Confidence-based routing** — auto-remediate high-confidence, escalate low-confidence
- **Policy engine** validates all remediation scripts against 4 compliance rules
- **Tamper-evident audit trail** with SHA-256 hash chain (RBI-compliant)
- **10 violation categories** with composite risk scoring
- **Executive decision packages** for violations requiring human judgment
- **Graceful degradation** — LLM failure falls back to rule-based analysis

## Domain Edge Cases

| Edge Case | How ABHEDYA Handles It |
|-----------|----------------------|
| **Consent retroactivity** for 340K legacy records | Differentiates pre-2023 vs post-2023 treatment per DPDP Act timeline |
| **RBI retention vs DPDP deletion** conflict | Column-level policy: financial columns retain 7 years, non-financial PII purges per DPDP |
| **PII in ML training data** (Aadhaar/PAN as features) | Creates synthetic violation, mandates differential privacy pipeline |
| **Shadow AI data leak** (customer data sent to external LLMs) | CRITICAL escalation to CISO, immediate DLP rules |
| **Novel conflicts** (catch-all) | LLM analyzes all violations for missed conflicts, creates `LLM-CONFLICT-*` synthetic violations |

## Tech Stack

| Component | Technology | Rationale |
|-----------|-----------|-----------|
| Agent Framework | LangGraph | Real state graph with conditional edges, not sequential |
| LLM | Groq (Llama 3.3 70B) | Free tier, 0.3s latency, open-source |
| RAG | ChromaDB | Lightweight vector DB for regulation embeddings |
| Backend | FastAPI + Python | Async, type-safe, auto-generated API docs |
| Frontend | Next.js + React + TypeScript + Tailwind | Real-time compliance dashboard with 7 tabs |
| Audit | Custom SHA-256 chain | Tamper-evident, meets RBI audit requirements |

## Getting Started

### Prerequisites

- Python 3.10+
- Node.js 18+
- Groq API key ([free at console.groq.com](https://console.groq.com/keys))

### Backend

```bash
cd abhedya
pip install -r requirements.txt

# Configure API keys
cp .env.example .env
# Edit .env and add your GROQ_API_KEY

# Start the API server
uvicorn api:app --host 0.0.0.0 --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) and click **Launch Scan**.

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/health` | GET | Health check with LLM provider status |
| `/api/scan` | POST | Full 4-agent compliance scan |
| `/api/pii/scan` | POST | Standalone PII detection on arbitrary text |
| `/api/regulatory/search` | POST | RAG search over regulatory knowledge base |
| `/api/infrastructure` | GET | View loaded infrastructure schema |
| `/api/audit` | GET | Tamper-evident audit trail with integrity verification |

## Impact

| Metric | Manual Audit | ABHEDYA |
|--------|-------------|---------|
| Full compliance scan | 40+ hours | **< 10 seconds** |
| Violation detection | 2-3 days | **Real-time** |
| Remediation scripting | 8+ hours/violation | **Auto-generated** |
| Quarterly cost | Rs. 15-20 lakh | **Near-zero marginal** |
| Penalty exposure detected | Reactive | **Rs. 250 crore proactive** |

## Project Structure

```
abhedya-compliance-engine/
├── abhedya/                    # Backend (Python + FastAPI)
│   ├── agents/                 # AI agent implementations
│   │   ├── orchestrator.py     # LangGraph workflow orchestration
│   │   ├── langgraph_workflow.py
│   │   ├── scout.py            # Regulatory intelligence agent
│   │   ├── wraith.py           # Adversarial scanning agent
│   │   ├── strategist.py       # Reasoning & conflict resolution
│   │   └── sentinel.py         # Remediation generation agent
│   ├── utils/                  # Shared utilities
│   │   ├── audit.py            # SHA-256 audit trail
│   │   ├── llm_client.py       # Multi-provider LLM client
│   │   ├── models.py           # Data models & enums
│   │   └── policy_engine.py    # Remediation validation engine
│   ├── data/                   # Regulatory texts & sample data
│   │   ├── regulations/        # DPDP Act, RBI guidelines
│   │   └── sample_infra/       # Sample infrastructure for demo
│   ├── api.py                  # FastAPI application
│   ├── app.py                  # Streamlit dashboard (alternative UI)
│   ├── requirements.txt
│   └── .env.example
├── frontend/                   # Frontend (Next.js + React)
│   ├── src/
│   │   ├── app/                # Next.js app router
│   │   ├── components/
│   │   │   ├── dashboard/      # Compliance dashboard components
│   │   │   └── ui/             # Reusable UI components
│   │   ├── lib/                # API client & utilities
│   │   └── types/              # TypeScript type definitions
│   ├── public/                 # Static assets
│   ├── package.json
│   └── next.config.ts
├── docs/
│   ├── ARCHITECTURE.md         # Detailed system design
│   ├── SUBMISSION.md           # Hackathon submission document
│   └── IMPACT.md               # Business impact analysis
└── README.md
```

## Team

**Team ABHEDYA** — Tejas Mane (Lead)

## License

This project was built for the ET Gen AI Hackathon 2026. All rights reserved.
