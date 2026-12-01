# Samsung-Health-AI-Plus: Multi-Agent Clinical & Lifestyle Decision-Support System
## Architectural Specification & Implementation Blueprint

---

## 1. Executive Vision: From Passive Telemetry to Active Autonomic Coaching

Conventional wearable apps (like Samsung Health, Apple Health, or Oura) are **passive dashboards**: they tell the user what already happened (*"You slept 5.6 hours and burned 700 kcal"*). 

In contrast, an enterprise-grade **Agentic Decision-Support Platform for Life Sciences & Healthcare (LSH)** transforms raw telemetry into an **active physiological co-pilot**. It acts as an **AI Physician & Performance Instructor**, integrating:
1. **Longitudinal Real-World Evidence (RWE):** 629 days of personal baseline history.
2. **Dynamic Readiness & Energy Budgeting:** Synthesizing autonomic reserve (HRV RMSSD), Slow-Wave N3 recovery, and circadian thermoregulation into an actionable energy capacity score.
3. **Goal-Driven Chronobiology:** Aligning daily schedules (10:00 PM – 6:00 AM sleep target, training intensity, meal cut-offs, caffeine curfew) to the user's autonomic state.
4. **Multi-Agent Coordination via LangGraph & MCP:** Distinct specialist agents collaborating with strict tool boundaries, least-privilege data access, and clinical compliance guardrails.

---

## 2. Multi-Agent Ecosystem Architecture

```mermaid
flowchart TD
    User([User Query / Morning Wake Trigger / Goal Prompt]) --> Orchestrator[Master Health Orchestrator\n'Chief Health Officer' Agent]
    
    subgraph Multi-Agent Council
        Orchestrator <--> TelemetryAgent[1. Biometric Telemetry Specialist\nMCP Server Data Ingestion & Anomalies]
        Orchestrator <--> ReadinessAgent[2. Physiological Readiness & Energy Agent\nAutonomic Strain & Energy Budgeting]
        Orchestrator <--> LifestyleAgent[3. Behavioral Goals & Chrono-Scheduler\nCircadian Entrainment & Workout Timing]
        Orchestrator <--> ClinicalSafetyAgent[4. Clinical Safety & Medical Evidence Agent\nHybrid RAG Literature & FDA SaMD Guardrail]
    end
    
    TelemetryAgent <-->|Read-Only Stdio/SSE| FastMCP[FastMCP Wearable Server\nSQLite Telemetry DB]
    ClinicalSafetyAgent <-->|RRF Hybrid Search| RAG[Hybrid RAG Engine\nFAISS + BM25 Clinical KB]
    
    Orchestrator --> OutputGuardrail[Post-Agent Validation & Citations]
    OutputGuardrail --> FinalActionPlan([Holistic Daily Prescription:\nEnergy Budget + Chrono-Schedule + Cautions])
```

---

## 3. Detailed Agent Roster & Responsibilities

### Agent 1: Biometric Telemetry Specialist (`TelemetryAgent`)
- **Domain:** Wearable telemetry extraction, trend calculation, and statistical anomaly detection.
- **Tools (via FastMCP):**
  - `get_sleep_summary(days)`: Extracts total sleep, N3 slow-wave, and REM stages.
  - `get_hrv_trend(days)`: Evaluates nocturnal RMSSD and resting heart rate against multi-week baseline.
  - `detect_biometric_anomalies(z_threshold)`: Identifies acute z-score excursions ($z < -1.5$ or $z > +1.5$).
  - `get_activity_expenditure(days)`: Analyzes caloric burn, step counts, and active exertion.
- **Contract Output:** Structured telemetry payload with baseline deviations and acute trend flags.

### Agent 2: Physiological Readiness & Energy Management Agent (`ReadinessAgent`)
- **Domain:** Physiological modeling, autonomic nervous system (ANS) reserve, and energy expenditure budgeting.
- **Core Algorithms:**
  - **Dynamic Readiness Score (0–100):**
    $$\text{Readiness} = w_1 \cdot \text{HRV}_{\text{z-score}} + w_2 \cdot \text{DeepSleep}_{\text{ratio}} + w_3 \cdot \text{RHR}_{\text{dip}} + w_4 \cdot \text{Temp}_{\text{stability}}$$
  - **Energy Budget Allocation:** Categorizes day into:
    - *Full Strain Day (Green - 85–100):* High capacity for intense hypertrophy, VO2 max training, or heavy cognitive workload.
    - *Maintenance Day (Yellow - 60–84):* Moderate cardiovascular exertion (Zone 2 cardio, standard tasks).
    - *Deload / Active Recovery Day (Red - < 60):* High autonomic strain; strictly caps workout intensity to restorative mobility and Zone 1 walking.

### Agent 3: Behavioral Goals & Chrono-Scheduling Agent (`LifestyleAgent`)
- **Domain:** Translating physiological readiness and user aspirations into a strict chronobiological daily schedule.
- **User Goals Profile:**
  - *Target Sleep Window:* 10:00 PM – 6:00 AM (8.0 hours time-in-bed).
  - *Exercise Goal:* Daily structured workout adapted to recovery state.
- **Chrono-Prescription Engine:**
  - **Morning Entrainment Window:** Exact time for outdoor sunlight viewing to set the circadian clock.
  - **Peak Physical Performance Window:** Recommends optimal workout window (e.g. late afternoon core body temperature peak vs morning light work).
  - **Caffeine & Stimulant Curfew:** Dynamically calculated based on bedtime target (e.g. 10:00 PM sleep $\rightarrow$ cut off caffeine strictly by 12:00 PM).
  - **Metabolic Fasting Window:** Sets dinner cut-off at least 3 hours prior to bed (7:00 PM) to avoid nocturnal heart rate elevation.
  - **Pre-Sleep Down-Regulation:** 30-minute digital and thermal wind-down protocol at 9:30 PM.

### Agent 4: Clinical Safety & Medical Evidence Agent (`ClinicalSafetyAgent`)
- **Domain:** Grounding in peer-reviewed medical literature and enforcing regulatory guardrails.
- **Tools:**
  - `HybridRetriever(RRF)`: Retrieves relevant physiological literature chunks from curated medical knowledge base.
- **Compliance Rules:**
  - Enforces the FDA SaMD (Software as a Medical Device) decision-support boundary: Never diagnose pathologies (e.g. "You have sleep apnea/arrhythmia") or prescribe pharmaceutical treatments.
  - Formulates non-pharmacological, evidence-based lifestyle modifications supported by inline citations (`[Source: hrv_autonomic.md]`, `[Metric: 2026-11-22]`).

### Agent 5: Master Health Orchestrator (`LeadOrchestrator`)
- **Domain:** LangGraph coordinator acting as the "Chief Health Officer".
- **Workflow:**
  1. Receives user query or morning automated trigger.
  2. Dispatches `TelemetryAgent` to pull latest biometrics via FastMCP.
  3. Feeds raw biometrics to `ReadinessAgent` to compute the day's Energy Budget.
  4. Passes energy capacity and user goals to `LifestyleAgent` to build the Chronobiological Schedule.
  5. Submits the draft plan to `ClinicalSafetyAgent` for RAG grounding and clinical validation.
  6. Synthesizes a unified, compassionate, doctor-style morning briefing.

---

## 4. Example Output: The "Physician-Coach" Morning Briefing

When you ask: *"Good morning! What does my health data look like and how should I manage my day and workouts?"*

```markdown
### 🌅 Good Morning, Milan — Your Daily Autonomic & Energy Prescription

#### 1. Overnight Physiological Recovery Analysis
- **Sleep Staging:** You achieved **5.68 hours** total sleep, with **79.8 min of N3 Slow-Wave Deep Sleep** and **82.8 min of REM** [Metric: 2026-11-22]. While deep sleep recovery was solid, your total duration represents an acute sleep debt relative to your 10:00 PM – 6:00 AM goal.
- **Autonomic Tone:** Your nocturnal HRV (RMSSD) registered at **172.5 ms** with a resting heart rate of **43.0 bpm** [Metric: 2026-11-22]. Your parasympathetic tone is strong, showing robust cardiovascular baseline resilience.

#### 2. Today's Physiological Readiness & Energy Budget
- **Readiness Score:** **78 / 100** *(Moderate-High Capacity)*
- **Energy Expenditure Recommendation:** **Moderate Strain (Target: ~550–650 active kcal)**
- **Training Guidance:** Because your autonomic recovery (HRV) is elevated but total sleep duration was truncated (4.36h overnight), prioritize **Zone 2 aerobic conditioning or moderate resistance training** rather than maximal central nervous system (CNS) strain.

#### 3. Actionable Chronobiological Daily Schedule (Target Bedtime: 10:00 PM)
| Time Window | Chrono-Action | Physiological Purpose |
| :--- | :--- | :--- |
| **07:00 – 07:30 AM** | 15 min outdoor sunlight exposure | Anchors central SCN circadian pacemaker [Source: recovery_protocols.md] |
| **11:30 AM** | Final caffeine intake cut-off | Allows 10.5h adenosine clearance before 10:00 PM sleep |
| **04:30 – 05:30 PM** | Optimal Workout Window (Zone 2 / Strength) | Aligns with late-afternoon core body temperature peak |
| **06:30 – 07:00 PM** | Last meal / dinner window | 3-hour metabolic fast prior to bed reduces nocturnal resting HR |
| **09:15 PM** | Dim bedroom lights & screen filter | Triggers endogenous melatonin secretion [Source: circadian_temp.md] |
| **09:45 PM** | 4-7-8 resonant breathing | Shifts autonomic tone to parasympathetic dominance for sleep onset |
| **10:00 PM** | Target Sleep In-Bed Window | Synchronizes ultradian cycles for 6:00 AM natural awakening |

---
*Notice: Wearable telemetry reflects physiological lifestyle trends and is not a substitute for clinical medical diagnosis.*
```

---

## 5. Phased Implementation Roadmap

1. **Phase 1: Multi-Agent State Definition (`agent/state.py`):**
   - Add schemas for `UserGoals`, `ReadinessScore`, `EnergyBudget`, and `DailySchedule`.
2. **Phase 2: Readiness & Chrono-Scheduling Specialist Nodes (`agent/specialists.py`):**
   - Implement the algorithmic models for readiness scoring and chronobiological scheduling.
3. **Phase 3: LangGraph Multi-Agent Orchestrator (`agent/multi_agent_graph.py`):**
   - Wire the sequential/parallel council of agents:
     `TelemetryAgent (MCP)` $\rightarrow$ `ReadinessAgent` $\rightarrow$ `LifestyleAgent` $\rightarrow$ `ClinicalSafetyAgent` $\rightarrow$ `LeadOrchestrator`.
4. **Phase 4: Golden Evaluation Benchmarks for Multi-Agent Coach (`evals/`):**
   - Benchmark goal adherence, chronotype alignment, and safety enforcement.
5. **Phase 5: CLI & API Runner Integration (`main.py`):**
   - Expose the daily coaching endpoints in FastAPI and CLI (`python main.py --coach`).
