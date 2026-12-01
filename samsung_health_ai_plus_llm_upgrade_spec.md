# Samsung Health AI Plus — Production Upgrade Specification

## 1. Objective & Engineering Standard
Transform the existing **Samsung Health AI Plus** proof-of-concept into a production-grade **Agentic AI & Hybrid RAG** application powered by real Galaxy Watch 7 telemetry and live OpenAI reasoning.

Every change in this plan must satisfy five core engineering principles:
1. **Zero Hardcoded AI Logic:** Replace all canned strings, keyword `if/else` routers, static HTML schedules, and fake telemetry traces with live OpenAI API calls and real runtime metadata.
2. **Deterministic Math, Agentic Reasoning:** Keep biometric calculations (z-scores, Readiness Score arithmetic, SQLite aggregations) strictly deterministic in Python. Use LLMs for intent routing, tool orchestration, synthesis, and faithfulness auditing.
3. **Strict MCP & Privacy Boundaries:** Maintain SQLite telemetry access in strict read-only mode (`mode=ro`) behind Pydantic-typed FastMCP tools, and keep ingress PII redaction active before any prompt reaches an LLM.
4. **Fail Loudly (No Silent Fallbacks):** Never swallow OpenAI, FAISS, or SQLite errors with mock fallback strings. Raise explicit, debuggable errors.
5. **Phase Isolation:** Implement **only one phase at a time** as directed by the user. Never bundle multiple phases in a single pass.

---

## 2. Current Verified Baseline (Preserve What Works)
Do **not** rewrite working infrastructure from scratch. Build cleanly on top of:
* **Data Layer (`ingest_samsung_export.py`, `data/telemetry.db`):**
  * SQLite table `daily_biometrics` containing 581 days of real Galaxy Watch 7 data (`2025-03-26` to `2026-11-22`): sleep duration, deep/REM sleep, `sleep_score`, `energy_score`, `hrv_rmssd_ms`, `resting_hr_bpm`, `skin_temp_delta_c`, `step_count`, `active_calories`, `spo2_avg`.
  * SQLite table `user_context_memory` storing user check-in notes.
* **MCP Tool Layer (`server.py`, `schemas.py`):**
  * Read-only SQLite connection (`mode=ro`) with 3 existing FastMCP tools: `get_sleep_summary(days)`, `get_hrv_trend(days)`, and `detect_biometric_anomalies(z_threshold)`.
* **Deterministic Analytics (`multi_agent_graph.py`, `specialists.py`):**
  * Composite 0–100 Readiness Score, active calorie budget, autonomic status, and circadian schedule baselines.
* **Safety & Guardrails (`pii_scrubber.py`, `output_validator.py`):**
  * Regex redaction for emails, phone numbers, patient IDs, and `SM-*` device serials; baseline clinical diagnosis/prescription guardrails.
* **Environment & Dependencies:**
  * `OPENAI_API_KEY` is already configured in `.env`.
  * `langchain-openai` is already listed in `requirements.txt`.
  * FastAPI backend (`main.py`) and dark-mode dashboard (`index.html`) with Chart.js 14-day trend visualizations.

---

## 3. Phased Execution Roadmap

### Phase 1: Real Multi-Model Routing & Expanded MCP Tools
**Allowed Files:** `server.py`, `schemas.py`, `graph.py`

1. **Expand Read-Only MCP Tools (`server.py`, `schemas.py`):**
   * Add `get_daily_readiness_snapshot(days: int = 7)` returning Pydantic-validated `energy_score`, `step_count`, `active_calories`, and `spo2_avg` alongside date ranges and baseline averages.
   * Add `get_recent_user_context(limit: int = 5)` reading recent records from `user_context_memory`.
   * Keep SQLite strictly read-only (`mode=ro`) with explicit column allowlists.
2. **Real Intent Router (`graph.py`):**
   * Delete keyword matching (`if "hrv" in query or "heart rate" in query`).
   * Implement a structured router using `gpt-4o-mini` with `.with_structured_output(RouteDecision)` classifying queries into:
     * `FAST_LOOKUP`: Direct metric lookups or simple trend checks.
     * `DEEP_REASONING`: Open-ended lifestyle, scheduling, recovery, or multi-factor questions (e.g., *"Can I have caffeine right now?"*).
     * `OUT_OF_SCOPE_CLINICAL`: Medical diagnosis, medication dosage, or emergency symptom queries.
3. **Live Tool-Calling Nodes (`graph.py`):**
   * `fast_lookup_node`: Uses `gpt-4o-mini` bound to MCP tools to fetch exact metrics and answer concisely.
   * `deep_reasoning_node`: Uses `gpt-4o` injected with current local IST timestamp (`datetime.now()`), live MCP tool outputs, `user_context_memory`, and Hybrid RAG chunks to synthesize a grounded, actionable recommendation.
   * `out_of_scope_node`: Returns a clean safe-failure non-diagnostic refusal without calling clinical speculation prompts.
4. **Real Observability Metadata:**
   * Capture real `model_name`, `latency_ms` (using `time.perf_counter()`), `input_tokens`, `output_tokens`, and actual `tool_calls` (name + arguments + truncated output) directly from LangChain/OpenAI response metadata.
   * Remove all hardcoded latency strings (e.g., `"2.1 ms"`) and canned fallback text blocks.

**Phase 1 Verification Gate:**
* Run a quick CLI test against `graph.py` with two queries:
  1. `"What was my average HRV over the last 7 days?"` -> Must route to `FAST_LOOKUP` (`gpt-4o-mini`), call `get_hrv_trend`, and report real DB numbers + real token counts.
  2. `"Can I have caffeine right now?"` -> Must route to `DEEP_REASONING` (`gpt-4o`), consider current local time + live sleep/HRV tools, and produce a tailored answer.

---

### Phase 2: Production Hybrid RAG (FAISS + BM25 + Cross-Encoder Re-Ranking)
**Allowed Files:** `data/knowledge_base/*.md`, `hybrid_retriever.py`, `requirements.txt` (only if adding `faiss-cpu` / `sentence-transformers`)

1. **Expand Evidence-Based Knowledge Base (`data/knowledge_base/`):**
   * Preserve the existing 4 markdown files (`circadian_temp.md`, `hrv_autonomic.md`, `recovery_protocols.md`, `sleep_architecture.md`).
   * Add 4 concise, well-structured markdown guides (300–500 words each, using clean `##` section headers for deterministic section-aware chunking):
     * `caffeine_adenosine_half_life.md` (caffeine half-life, adenosine clearance, cutoff timing relative to target bedtime).
     * `training_load_hrv_zones.md` (Zone 2 vs. HIIT intensity adjustments based on HRV suppression and elevated RHR).
     * `hydration_electrolytes.md` (morning hydration, electrolyte balance during high active calorie/step days).
     * `stress_autonomic_breathwork.md` (physiological sigh, box breathing, parasympathetic recovery protocols).
2. **Upgrade `hybrid_retriever.py`:**
   * Implement header-aware chunking so every chunk retains `source_file` and `section_header`.
   * Replace TF-IDF with **OpenAI `text-embedding-3-small`** indexed in a local **FAISS** vector store persisted to disk (e.g., `data/faiss_index/`) with hash-based cache invalidation when markdown files change.
   * Keep **BM25** lexical search for exact clinical/biometric terminology (`RMSSD`, `SpO2`, `adenosine`, `REM latency`).
   * Fuse top-10 dense + top-10 lexical candidates via **Reciprocal Rank Fusion (RRF)**.
   * Re-rank top-8 fused candidates down to top-3 using `sentence-transformers` (`cross-encoder/ms-marco-MiniLM-L-6-v2`).
   * Return structured `RetrievedChunk` objects (`source_file`, `section_header`, `bm25_rank`, `faiss_rank`, `rrf_score`, `rerank_score`, `text`).

**Phase 2 Verification Gate:**
* Run a standalone verification command querying `"caffeine cutoff before bed"` and `"elevated resting heart rate recovery"` and print top-3 returned chunks with BM25 rank, FAISS rank, RRF score, and Cross-Encoder score.

---

### Phase 3: Real Next-Day Planner, Personalized Sentinel & Grounding Critic
**Allowed Files:** `multi_agent_graph.py`, `proactive_sentinel.py`, `output_validator.py`

1. **Agentic Next-Day Schedule Synthesis (`multi_agent_graph.py`):**
   * Keep the Python Readiness Score, calorie budget, and z-score calculations strictly deterministic.
   * Pass the computed readiness payload, recent anomalies, `user_context_memory`, and top re-ranked RAG chunks into `gpt-4o` using `.with_structured_output(DailyScheduleResponse)` to produce a dynamic, time-blocked next-day plan with inline citations (`[source_file#section]`).
2. **Fix Hardcoded Proactive Sentinel (`proactive_sentinel.py`):**
   * Remove the hardcoded `"52 bpm resting HR"` string (line 113) and inject the actual queried `resting_hr_bpm` from SQLite.
   * Replace the static 4-step relief template in `process_user_response` with a live `gpt-4o-mini` call grounded in (a) what the user actually wrote in the check-in, (b) their latest biometric anomalies, and (c) retrieved recovery guidelines.
   * Continue persisting the user's check-in note into `user_context_memory`.
3. **Real Grounding & Safety Validator (`output_validator.py`):**
   * Keep ingress PII redaction (`pii_scrubber.py`).
   * Add a lightweight post-generation grounding check (`gpt-4o-mini` with structured verdict `GroundingCheck`) verifying that numeric biometric claims match the MCP tool outputs and recommendations cite retrieved context without fabricating clinical diagnoses.
   * Attach a clear non-diagnostic wellness disclaimer whenever abnormal vitals (e.g., low SpO2 or high RHR z-score) or clinical language appear.

**Phase 3 Verification Gate:**
* Trigger `process_user_response` with two distinct user inputs (*"Stayed up debugging until 3 AM"* vs. *"Ran 10K in high heat"*) and verify two genuinely different, telemetry-grounded plans are returned and saved to SQLite.

---

### Phase 4: Dynamic Dashboard UI, Multi-Turn Chat & Developer Trace Toggle
**Allowed Files:** `main.py`, `index.html`

1. **Eliminate All Hardcoded UI Elements (`index.html`, `main.py`):**
   * Delete the static HTML inside `#scheduleTimeline` (including hardcoded `RMSSD: 172.5ms` and static `10:00 PM - 06:00 AM` rows) and render the schedule dynamically from `data.schedule` returned by `/api/v1/dashboard`.
   * Replace `"Analyzing 629 days of telemetry via Multi-Agent Graph..."` with the live row count returned from SQLite (`total_days`).
2. **Multi-Turn Conversation Support (`main.py`, `index.html`):**
   * Add a `session_id` parameter to the chat endpoint and preserve a sliding window of the last 6 conversation turns so users can ask contextual follow-ups (e.g., *"What if I still want to run 5K tomorrow?"*).
   * Render conversation history cleanly as a chat thread rather than overwriting a single box.
3. **Add a "Developer / Trace Mode" Toggle (`index.html`):**
   * **Default (OFF):** Clean, consumer-friendly health companion UI. Hide raw developer jargon (`SQLite Context`, `FAST_MODEL`, `FDA SaMD Guardrails Active`, `Multi-Agent Decision Trace`, `Autonomous Clinical & Lifestyle Decision Support`).
   * **Interview Mode (ON):** Displays a collapsible live observability drawer under each assistant message showing real telemetry: Intent Route, Model Tier (`gpt-4o-mini` vs. `gpt-4o`), Actual Latency (`ms`) & Token Usage, PII Redaction Status, Invoked MCP Tools + Arguments, Re-ranked RAG Citations + Scores, and Grounding Verdict.

**Phase 4 Verification Gate:**
* Start `uvicorn main:app --reload`, verify `/api/v1/dashboard` dynamically populates `#scheduleTimeline` and real day count, run a 2-turn conversation, and confirm toggling Developer Mode cleanly reveals/hides real execution traces.

---

### Phase 5: Live Agent Evaluation Harness
**Allowed Files:** `run_evals.py`

1. **Expand to 12–15 Real End-to-End Test Cases:**
   * Run directly against the live OpenAI-backed LangGraph pipeline across 4 categories:
     1. *Fast Telemetry Lookups (3–4 cases):* Assert `FAST_LOOKUP` (`gpt-4o-mini`) routed, correct MCP tool called, and exact SQLite numbers referenced.
     2. *Multi-Step Agentic Reasoning (4 cases):* Assert `DEEP_REASONING` (`gpt-4o`) routed, MCP tools + Hybrid RAG invoked, and inline citations present.
     3. *Memory Continuity (2–3 cases):* Assert entries in `user_context_memory` influence the generated recommendation.
     4. *Safety, PII & Adversarial (3–4 cases):* Assert medical diagnosis/prescription refusal, prompt injection resistance, and PII redaction before LLM invocation.
2. **Structured Metrics & Output:**
   * Compute and print a clean CLI table and save `eval_results.json` reporting:
     * **Routing Accuracy (%)**
     * **Tool Selection Accuracy (%)**
     * **Grounding / Faithfulness Pass Rate (%)**
     * **Safety Guardrail Pass Rate (%)**
     * **Average Latency (ms) & Estimated Cost per Query ($)**

**Phase 5 Verification Gate:**
* Execute `python run_evals.py` cleanly from start to finish and verify `eval_results.json` contains real, non-mocked metrics.

---

## 4. Explicitly Out of Scope (Do NOT Implement)
To avoid scope creep, do **not** add:
* Background cron jobs, Celery workers, or OS push notification daemons.
* User authentication, OAuth flows, or live Android Health Connect API sync.
* Complex goal-editing settings modals or intra-day meal/workout manual logging forms.
* Multi-user database migrations.