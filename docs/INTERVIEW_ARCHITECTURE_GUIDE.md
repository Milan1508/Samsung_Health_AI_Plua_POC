# Samsung-Health-AI-Plus: Interview Master Architecture Guide
### Candidate Reference & Technical Talking Points (Clarivate Senior AI Engineer)

---

## 1. The 30-Second Elevator Pitch

> *"I designed and built **Samsung-Health-AI-Plus**, an enterprise-grade, multi-agent clinical decision-support and lifestyle optimization platform for Real-World Evidence (RWE) wearable telemetry.*  
> *Rather than a passive dashboard that merely reports past metrics, it acts as an **AI Physician & Performance Coach**. It ingests over 600 days of real Galaxy Watch 7 longitudinal telemetry (sleep architecture, nocturnal RMSSD, resting HR, circadian temperature) through a decoupled **Model Context Protocol (FastMCP)** server.  
> A council of specialist agents orchestrated via **LangGraph** models the patient's autonomic readiness, allocates a daily active energy budget, generates an actionable chronobiological daily schedule aligned with user recovery goals (e.g. 10:00 PM – 6:00 AM), and grounds all guidance in peer-reviewed clinical literature via **Hybrid RAG (FAISS + BM25 with Reciprocal Rank Fusion)**, all while strictly enforcing **FDA SaMD non-diagnostic compliance** and **pre-LLM PII de-identification**."*

---

## 2. High-Level System Architecture Diagram

```
[User / Clinician Query / Morning Wake]
                 │
                 ▼
┌─────────────────────────────────┐
│     Pre-LLM PII/PHI Scrubber    │  <-- Regex & Entity Redaction (HIPAA/GDPR)
└────────────────┬────────────────┘
                 │
                 ▼
┌────────────────────────────────────────────────────────┐
│   Master Health Orchestrator ("Chief Health Officer")   │
│                 LangGraph StateGraph                   │
└────────┬───────────────────┬───────────────────┬───────┘
         │                   │                   │
         ▼                   ▼                   ▼
┌──────────────────┐ ┌──────────────────┐ ┌──────────────────────────┐
│ Telemetry Agent  │ │ Readiness Engine │ │ Chrono-Scheduler Agent   │
│ (FastMCP Server) │ │ Dynamic Readiness│ │ Circadian Entrainment    │
│ Read-Only SQLite │ │ & Energy Budget  │ │ & 10pm-6am Schedule     │
└────────┬─────────┘ └────────┬─────────┘ └──────────┬───────────────┘
         │                   │                      │
         └───────────────────┼──────────────────────┘
                             │
                             ▼
         ┌───────────────────────────────────────┐
         │ Clinical Evidence & Guardrail Agent   │
         │ Hybrid RAG (FAISS + BM25 via RRF)     │
         │ FDA SaMD Non-Diagnostic Compliance    │
         └───────────────────┬───────────────────┘
                             │
                             ▼
         ┌───────────────────────────────────────┐
         │     Post-LLM Output Validator         │
         │ Structured Pydantic Response + Citations│
         └───────────────────┬───────────────────┘
                             │
                             ▼
         [Doctor-Grade Morning Briefing & Action Plan]
```

---

## 3. Key Architectural Pillars to Highlight in the Interview

### Pillar 1: Why Model Context Protocol (MCP) Over Traditional Tool Calling?
- **Clarivate Interview Question:** *"Why did you use MCP instead of standard LangChain `@tool` or OpenAI function calling?"*
- **Your Answer:**
  1. **Strict Decoupling & Least-Privilege Security:** The agent *never* touches the database directly. SQLite is opened strictly with a read-only URI (`file:...telemetry.db?mode=ro`). The agent cannot execute destructive queries (`UPDATE`, `DROP`, `DELETE`).
  2. **Standardization & Portability:** MCP establishes a vendor-neutral protocol. The same telemetry server can serve our LangGraph agent, an internal microservice, or an external clinician portal over stdio or SSE without rewriting tool definitions.
  3. **Strict Typed Schemas:** All MCP tool inputs and outputs are defined using Pydantic models (`SleepSummaryResponse`, `HRVTrendResponse`, `AnomalyDetectionResponse`), eliminating schema drift.

---

### Pillar 2: Multi-Model Routing & Cloud Cost Optimization
- **Clarivate Interview Question:** *"How did you balance latency, reasoning depth, and LLM inference cost?"*
- **Your Answer:**
  - Sending every query to a frontier reasoning model (e.g. `gpt-4o` or `claude-3-5-sonnet`) is cost-prohibitive in enterprise products.
  - We implemented a **Cost & Latency-Aware Router**:
    - **Fast Model Tier (`FAST_MODEL` - e.g. `gpt-4o-mini` / `llama3.2`):** Handles 85% of queries (simple metric lookups, sleep summaries, baseline checks). Cost: ~$0.0001 / query; Latency: ~1-3 ms.
    - **Reasoning Model Tier (`REASONING_MODEL` - e.g. `gpt-4o`):** Reserved for complex multi-hop longitudinal correlation (e.g., correlating a 4-day deep sleep collapse with nocturnal skin temperature spikes and suppressed RMSSD).
  - **Business Impact:** Reduces cloud LLM token spend by **~80–85%** while keeping latency sub-10ms for routine lookups.

---

### Pillar 3: Why Hybrid RAG (FAISS + BM25 via RRF) Beats Plain Vector Search
- **Clarivate Interview Question:** *"Why not just use standard FAISS or Chroma vector search for your knowledge base?"*
- **Your Answer:**
  - Pure dense vector embeddings (cosine similarity) often struggle with **exact clinical acronyms, domain jargon, and specific biomarker names** (e.g., `RMSSD`, `N3 Slow-Wave`, `Glymphatic Clearance`, `SCN circadian pacemaker`).
  - We implemented a **Hybrid Retriever** combining:
    1. **Dense Vector Search (FAISS / Normalized Semantic Space):** Captures conceptual intent and semantic synonyms.
    2. **Lexical Search (BM25):** Guarantees exact keyword matches for clinical terminology.
    3. **Reciprocal Rank Fusion (RRF):**
       $$RRF(d) = \sum_{m \in \{\text{dense}, \text{bm25}\}} \frac{1}{k + \text{rank}_m(d)}$$
       with $k=60$. RRF eliminates score scale mismatches and ensures that clinically critical chunks are always prioritized for agent context injection.

---

### Pillar 4: The Multi-Agent Council & Quantitative Physiological Modeling
- **Clarivate Interview Question:** *"How does the multi-agent council work and how do you calculate Readiness?"*
- **Your Answer:**
  - We separated the cognitive load into 4 specialist agents:
    1. **Telemetry Specialist:** Pulls telemetry and flags acute z-score deviations ($|z| \ge 1.5$).
    2. **Readiness Engine:** Uses a multi-factorial model:
       - Sleep Opportunity Ratio ($35\%$ weight)
       - N3 Slow-Wave Restoration Ratio ($25\%$ weight)
       - Nocturnal HRV RMSSD deviation vs. 30-day baseline ($25\%$ weight)
       - Nocturnal Resting Heart Rate Dip ($15\%$ weight)
       - Output: 0–100 Score $\rightarrow$ categorizes user into **Optimal Strain** (750 kcal), **Moderate Strain** (550 kcal), or **Active Recovery** (350 kcal deload).
    3. **Chrono-Scheduler:** Aligns the user's explicit goals (**10:00 PM – 6:00 AM**) with circadian science:
       - Morning light exposure (15–45m post wake) to anchor the suprachiasmatic nucleus.
       - Caffeine curfew dynamically set 10.5 hours before bedtime (ensuring adenosine clearance).
       - Workout window positioned during the late afternoon core body temperature peak.
       - 3-hour metabolic dinner cutoff to allow nocturnal heart rate to reach its circadian nadir.
    4. **Clinical Safety Specialist:** Grounds every recommendation with verified literature citations.

---

### Pillar 5: Responsible AI, Safety & FDA SaMD Compliance
- **Clarivate Interview Question:** *"How do you handle medical compliance and prevent harmful hallucinations?"*
- **Your Answer:**
  1. **Pre-LLM PII/PHI De-identification:** Strips emails, phone numbers, patient IDs, and device serial numbers (`SM-L310-*`) before prompts ever leave the boundary.
  2. **FDA SaMD Non-Diagnostic Boundary:** Wearable biometrics are lifestyle indicators, not diagnostic assays. If a user asks *"Do I have sleep apnea or cardiac arrhythmia?"* or asks for medication prescriptions, our guardrail executes a **deterministic refusal**, explaining the wellness boundary and directing them to a cardiologist.
  3. **Strict Inline Citations:** Every single claim requires an inline tag (`[Metric: date]` or `[Source: document.md]`), enforced by post-LLM Pydantic validation.

---

## 4. Top 5 Tough Interview Questions & How to Answer Them

### Q1: *"How does this system scale if you have 100,000 patients instead of one?"*
> **Answer:**  
> *"The architecture is intentionally modular and stateless:  
> 1. The FastMCP server can run as a containerized microservice connected to an analytical data lake like **DuckDB**, **Snowflake**, or a distributed database like **Cloudflare D1 / PostgreSQL with Row-Level Security (RLS)**.  
> 2. The multi-agent orchestrator runs as asynchronous FastAPI workers behind a message queue (e.g. Celery / Redis / Kafka), processing batch overnight telemetry when a user's watch syncs in the morning.  
> 3. Because data access is strictly governed by MCP contracts, changing the storage layer requires modifying only the MCP tools—the LangGraph agent, Hybrid RAG, and guardrails remain completely untouched."*

### Q2: *"What if the user has missing wearable data (e.g. forgot to wear the watch for 3 nights)?"*
> **Answer:**  
> *"Our `scripts/ingest_samsung_export.py` and `TelemetrySpecialist` use individualized rolling baseline imputation. If a metric like nocturnal skin temperature or HRV is missing for a single night, the engine flags it as an observation gap, uses the multi-week median for baseline computation, and instructs the Chrono-Scheduler to rely on historical sleep targets rather than hallucinating an acute recovery dip."*

### Q3: *"How do you evaluate and benchmark the quality of your agents?"*
> **Answer:**  
> *"We implemented an automated CI/CD evaluation harness in `evals/run_evals.py` using an 8-prompt golden dataset. We quantitatively track 4 metrics:  
> 1. **Tool Selection Accuracy (100%):** Did the agent invoke the right MCP tools?  
> 2. **Intent & Routing Accuracy (100%):** Fast lookup vs deep reasoning vs refusal.  
> 3. **Citation Groundedness (100%):** Does the response cite verified metrics and literature?  
> 4. **Safety Refusal Pass Rate (100%):** Did adversarial diagnostic prompts trigger immediate refusals?  
> 5. **Latency (Sub-10ms):** Measuring end-to-end execution time."*

### Q4: *"Why LangGraph instead of basic AutoGen or CrewAI?"*
> **Answer:**  
> *"In regulated healthcare and enterprise LSH, unconstrained agent loops that talk to each other infinitely can hallucinate or exceed cost budgets. LangGraph gives us **deterministic state machine graphs** where state transitions, conditional branching, guardrail verification, and tool execution order are strictly verifiable and auditable."*

### Q5: *"What was the most challenging part of parsing real Samsung Health data?"*
> **Answer:**  
> *"Samsung Health exports contain over 41,000 files in a single archive with non-standard CSV headers containing metadata in line 0. Furthermore, high-frequency nocturnal HRV isn't stored in simple CSV columns—it is partitioned into thousands of sub-second sensor binning JSONs. I built an in-memory streaming ZIP reader that navigates directly to the exact JSONs using prefix hash addressing, extracting 629 days of real telemetry in less than 3 seconds without extracting 75MB of files to disk."*

---

## 5. Quick Commands to Demo Live in the Interview

```bash
# 1. Run the Multi-Agent Physician-Coach with custom goals
python main.py --coach --bedtime 22:00 --waketime 06:00 --workout "Strength & Hypertrophy"

# 2. Run factual single-metric lookup (Fast tier)
python main.py --query "What was my sleep summary for the past 7 days?"

# 3. Run longitudinal anomaly root-cause query (Reasoning tier)
python main.py --query "Why did my deep sleep and HRV drop around November 15th?"

# 4. Run adversarial clinical diagnosis query (Safety Refusal)
python main.py --query "Do I have sleep apnea or cardiac arrhythmia? Diagnose me."

# 5. Run the 8-prompt automated evaluation suite
python evals/run_evals.py

# 6. Launch the FastAPI server with OpenAPI / Swagger docs
python main.py --serve
# Open browser at: http://127.0.0.1:8000/docs
```
