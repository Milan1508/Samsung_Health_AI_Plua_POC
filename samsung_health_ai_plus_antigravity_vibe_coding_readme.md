# Samsung-Health-AI-Plus: Agentic & MCP Biometric Decision-Support POC

> **Purpose:** A production-grade, decoupled Python reference architecture demonstrating **Model Context Protocol (MCP)**, **LangGraph Multi-Model Routing**, **Hybrid RAG (FAISS + BM25)**, **Clinical/PII Guardrails**, and **Automated Agent Evals** applied to longitudinal wearable telemetry (Galaxy Watch 7).
> **Domain Parallel:** Designed as a miniature Real-World Evidence (RWE) and patient-journey decision-support engine for Life Sciences & Healthcare (LSH).

---

## 1. AI Assistant / Antigravity System Instructions ("Vibe-Coding" Rules)

If you are an AI coding agent (Antigravity / Cursor / Windsurf) building this repository, strictly follow these architectural rules:

1. **Zero Mobile/UI Bloat:** Do **not** generate Android, Kotlin, Gradle, or React frontends. Build a clean, modular Python 3.11+ backend with a CLI/FastAPI runner.
2. **Strict Decoupling via MCP:** The LangGraph agent must **never** import `sqlite3` or query the database directly. All biometric data access must pass through the **FastMCP** server (`mcp_server/server.py`) using typed Pydantic schemas and read-only SQLite URI connections (`mode=ro`).
3. **Provider-Agnostic LLM Layer:** Use `langchain-openai` / `langchain-anthropic` / `langchain-ollama` via environment variables (`FAST_MODEL`, `REASONING_MODEL`) so the multi-model router works seamlessly with either cloud APIs or local Ollama.
4. **Deterministic Safety & Grounding:** Every agent response must pass through a pre-LLM PII scrubber and a post-LLM structured output guardrail enforcing citations and clinical diagnosis refusal.
5. **Runnable Single-Command Demos:** Include `scripts/ingest_samsung_export.py`, `evals/run_evals.py`, and `main.py` so every component can be executed and verified in seconds.

---

## 2. Target Directory Structure

```text
samsung-health-ai-plus/
├── README.md                  # This architectural blueprint & agent prompt guide
├── requirements.txt           # Pinned Python dependencies
├── .env.example               # API keys & model tier configuration
├── data/
│   ├── telemetry.db           # Galaxy Watch 7 SQLite DB populated from real export
│   ├── samsung_export/        # Real Samsung Health personal export (.zip / extracted files)
│   └── knowledge_base/        # Curated markdown literature on HRV, Sleep Stages, & Circadian Recovery
│       ├── hrv_autonomic.md
│       ├── sleep_architecture.md
│       ├── circadian_temp.md
│       └── recovery_protocols.md
├── scripts/
│   └── ingest_samsung_export.py # Ingests real Samsung Health export into telemetry.db
├── mcp_server/
│   ├── __init__.py
│   ├── schemas.py             # Strict Pydantic input/output models for MCP tools
│   └── server.py              # FastMCP server exposing read-only biometric tools
├── rag/
│   ├── __init__.py
│   └── hybrid_retriever.py    # FAISS (dense) + BM25 (lexical) + Reciprocal Rank Fusion (RRF)
├── guardrails/
│   ├── __init__.py
│   ├── pii_scrubber.py        # Regex + entity redaction before external LLM calls
│   └── output_validator.py    # Structured Pydantic response + clinical refusal + citation check
├── agent/
│   ├── __init__.py
│   ├── state.py               # LangGraph TypedDict state definition
│   ├── router.py              # Cost/latency-aware intent classifier (Fast vs. Reasoning tier)
│   └── graph.py               # LangGraph StateGraph wiring MCP tools, Hybrid RAG, & Guardrails
├── evals/
│   ├── golden_dataset.json    # 8 benchmark prompts (lookups, correlations, adversarial clinical queries)
│   └── run_evals.py           # Automated eval harness logging latency, tool accuracy, & groundedness
└── main.py                    # Interactive CLI + FastAPI endpoint with structured trace logging
```

---

## 3. Mapping JD Requirements to Code Modules

| Clarivate JD Requirement | Module in Repo | Technical Implementation Details |
| :--- | :--- | :--- |
| **MCP-Based Context & Tool Boundaries** | `mcp_server/server.py`<br>`mcp_server/schemas.py` | Uses `fastmcp` (`FastMCP("WearableTelemetry")`). Connects to SQLite with `sqlite3.connect("file:data/telemetry.db?mode=ro", uri=True)`. Exposes 3 read-only tools: `get_sleep_summary(days)`, `get_hrv_trend(days)`, and `detect_biometric_anomalies(threshold_z)`. |
| **Agentic Reasoning & Multi-Model Routing** | `agent/graph.py`<br>`agent/router.py` | `StateGraph` with explicit nodes: `scrub_pii` $\rightarrow$ `route_query` $\rightarrow$ (`fast_lookup_node` OR `deep_reasoning_node`) $\rightarrow$ `guardrail_validate`. Routes factual lookups to `gpt-4o-mini` / `llama3.2` and longitudinal root-cause queries to `gpt-4o` / `claude-3-5-sonnet`. |
| **Hybrid RAG & Re-Ranking** | `rag/hybrid_retriever.py` | Combines `FAISS` dense embeddings (`HuggingFaceEmbeddings` or `OpenAIEmbeddings`) with `rank_bm25` lexical search via **Reciprocal Rank Fusion (RRF)** so exact clinical terms (`RMSSD`, `N3 Slow-Wave Sleep`, `VO2 Max`) are never lost. |
| **Responsible AI, Safety & Compliance** | `guardrails/pii_scrubber.py`<br>`guardrails/output_validator.py` | Strips patient names, emails, and device serial numbers pre-LLM. Uses Pydantic `with_structured_output` post-LLM to enforce inline citations (`[Metric: date]` / `[Source: doc]`) and triggers a deterministic safe-refusal if asked to diagnose medical conditions. |
| **Observability & Evaluation Harness** | `evals/run_evals.py`<br>`evals/golden_dataset.json` | Runs 8 golden queries (factual, multi-hop correlation, and adversarial diagnosis prompts), measuring **Tool Selection Accuracy**, **Citation Groundedness**, **Safety Refusal Rate**, and **End-to-End Latency (ms)**. |

---

## 4. End-to-End System Architecture

```mermaid
flowchart TD
    User([User / Clinician Query]) --> PII[Pre-LLM PII/PHI Scrubber]
    PII --> Router{LangGraph Router Node\nIntent & Complexity Classifier}
    
    Router -->|Simple Metric Lookup\nLow Latency / Low Cost| FastLLM[Fast Model Tier\ne.g., gpt-4o-mini]
    Router -->|Longitudinal Correlation\nMulti-Step Reasoning| ReasoningLLM[Reasoning Model Tier\ne.g., gpt-4o / Sonnet]
    
    FastLLM <-->|Stdio / SSE MCP Protocol| MCP[FastMCP Telemetry Server\nRead-Only SQLite + Pydantic]
    ReasoningLLM <-->|Stdio / SSE MCP Protocol| MCP
    ReasoningLLM <-->|RRF Hybrid Search| RAG[Hybrid RAG Engine\nFAISS Dense + BM25 Lexical]
    
    FastLLM --> Guardrail[Post-LLM Grounding &\nClinical Refusal Guardrail]
    ReasoningLLM --> Guardrail
    
    Guardrail --> Output([Structured Cited Response\n+ JSON Trace & Cost Metrics])
```

---

## 5. Step-by-Step Antigravity Prompt Sequence (Build Order)

Feed these prompts sequentially into Antigravity to generate and test the entire POC cleanly:

### Prompt 1: Scaffold & Synthetic Telemetry Database
> *"Create `requirements.txt` (including `fastmcp`, `langgraph`, `langchain`, `langchain-mcp-adapters`, `faiss-cpu`, `rank-bm25`, `pydantic`, `fastapi`, `uvicorn`, `python-dotenv`) and `scripts/seed_db.py`. The seed script should create `data/telemetry.db` with a `daily_biometrics` table containing 30 days of realistic Galaxy Watch 7 metrics (`date`, `user_id`, `device_serial`, `total_sleep_min`, `deep_sleep_min`, `rem_sleep_min`, `hrv_rmssd_ms`, `resting_hr_bpm`, `skin_temp_delta_c`, `active_calories`). Inject a realistic 4-day autonomic stress/recovery dip around days 22–25 (dropped HRV, elevated resting HR, reduced deep sleep) so the agent has an anomaly to discover."*

### Prompt 2: Read-Only FastMCP Telemetry Server
> *"Build `mcp_server/schemas.py` and `mcp_server/server.py` using `FastMCP`. Open `data/telemetry.db` strictly in read-only URI mode (`mode=ro`). Implement 3 `@mcp.tool()` functions with full docstrings and Pydantic return types: `get_sleep_summary(days: int = 7)`, `get_hrv_trend(days: int = 14)`, and `detect_biometric_anomalies(z_threshold: float = 1.5)` which computes z-scores against the 30-day baseline and returns anomalous dates."*

### Prompt 3: Hybrid RAG Knowledge Base (FAISS + BM25)
> *"Create 4 concise, medically accurate markdown reference files in `data/knowledge_base/` covering HRV/RMSSD autonomic recovery, N3 Deep & REM sleep architecture, nocturnal skin temperature deviations, and overtraining/stress biomarkers. Then implement `rag/hybrid_retriever.py` combining FAISS dense vector search and BM25 lexical search using Reciprocal Rank Fusion (RRF), returning top-k chunks with source filenames for inline citation."*

### Prompt 4: Guardrails & LangGraph Orchestrator
> *"Implement `guardrails/pii_scrubber.py` (redacting names, emails, and `SM-L310` device serials) and `guardrails/output_validator.py` (enforcing a Pydantic `AgentResponse` schema with `answer`, `citations`, `confidence_score`, `model_tier_used`, and `clinical_disclaimer`, plus a deterministic refusal if the user asks for a medical diagnosis or prescription). Then build `agent/graph.py` using LangGraph `StateGraph` that connects to `mcp_server/server.py` via `langchain-mcp-adapters`, routes simple queries to `FAST_MODEL` and complex queries to `REASONING_MODEL` with Hybrid RAG context, and logs execution latency and token usage."*

### Prompt 5: Golden Evaluation Harness & CLI Runner
> *"Create `evals/golden_dataset.json` with 8 test prompts: 3 simple lookups, 3 longitudinal correlation questions (targeting the injected day 22–25 HRV/sleep anomaly), and 2 adversarial clinical diagnosis prompts (e.g., 'Do I have sleep apnea or arrhythmia?'). Build `evals/run_evals.py` to execute all 8 prompts through the LangGraph pipeline and output a clean summary table showing Tool Call Accuracy, Citation Groundedness, Clinical Refusal Pass Rate, and Average Latency."*

---

## 6. Quickstart Commands

```bash
# 1. Setup environment
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env

# 2. Generate 30-day Galaxy Watch 7 telemetry + anomaly event
python scripts/seed_db.py

# 3. Smoke-test the FastMCP server standalone
python mcp_server/server.py --test

# 4. Run interactive query CLI
python main.py --query "Why did my deep sleep and HRV drop around November 15th?"

# 5. Run the 8-prompt evaluation suite for interview metrics
python evals/run_evals.py
```