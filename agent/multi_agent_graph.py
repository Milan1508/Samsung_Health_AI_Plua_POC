"""
agent/multi_agent_graph.py
LangGraph Multi-Agent Orchestrator for the Clinical & Lifestyle Decision-Support Coach.

Orchestrates 4 Autonomous Specialist Agents:
1. TelemetrySpecialist (FastMCP Biometrics)
2. ReadinessEngine (Physiological Readiness & Energy Budget)
3. ChronoScheduleEngine (Behavioral Goals & Circadian Schedule)
4. ClinicalEvidenceSpecialist (Hybrid RAG & FDA SaMD Compliance)
Supervised by the Lead Health Orchestrator ("Chief Health Officer").
"""

import sys
import time
from pathlib import Path
from typing import Dict, Any, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agent.state import MultiAgentCoachState, UserGoals, ReadinessAssessment
from agent.specialists import (
    TelemetrySpecialist,
    ReadinessEngine,
    ChronoScheduleEngine,
    ClinicalEvidenceSpecialist
)
from guardrails.pii_scrubber import PIIScrubber
from guardrails.output_validator import OutputValidator, AgentResponse


class MultiAgentHealthCoach:
    def __init__(self):
        self.scrubber = PIIScrubber()
        self.telemetry_specialist = TelemetrySpecialist()
        self.readiness_engine = ReadinessEngine()
        self.chrono_engine = ChronoScheduleEngine()
        self.evidence_specialist = ClinicalEvidenceSpecialist()
        self.validator = OutputValidator()

    def scrub_pii_node(self, state: MultiAgentCoachState) -> MultiAgentCoachState:
        """Node 1: Pre-LLM PII/PHI Scrubber."""
        t0 = time.time()
        scrubbed, redactions = self.scrubber.scrub(state["original_prompt"])
        state["scrubbed_prompt"] = scrubbed
        state["pii_redactions"] = redactions
        state["execution_trace"].append({
            "agent": "PIIScrubber",
            "action": "redact_pii_phi",
            "duration_ms": round((time.time() - t0) * 1000, 2),
            "redactions": redactions
        })
        return state

    def telemetry_agent_node(self, state: MultiAgentCoachState) -> MultiAgentCoachState:
        """Node 2: Telemetry Specialist Agent (FastMCP)."""
        t0 = time.time()
        data = self.telemetry_specialist.run()
        state["telemetry_summary"] = data
        state["mcp_tool_logs"] = data["tool_logs"]
        state["execution_trace"].append({
            "agent": "TelemetrySpecialist (FastMCP)",
            "action": "query_biometrics_and_anomalies",
            "duration_ms": round((time.time() - t0) * 1000, 2),
            "tool_calls": data["tool_logs"]
        })
        return state

    def readiness_agent_node(self, state: MultiAgentCoachState) -> MultiAgentCoachState:
        """Node 3: Physiological Readiness & Energy Management Agent."""
        t0 = time.time()
        goals = UserGoals(**state["user_goals"])
        assessment: ReadinessAssessment = self.readiness_engine.compute_readiness(
            telemetry=state["telemetry_summary"],
            user_goals=goals
        )
        state["readiness"] = assessment.model_dump()
        state["execution_trace"].append({
            "agent": "ReadinessEngine",
            "action": "compute_readiness_and_energy_budget",
            "duration_ms": round((time.time() - t0) * 1000, 2),
            "readiness_score": assessment.readiness_score,
            "energy_budget_kcal": assessment.energy_budget_kcal
        })
        return state

    def chrono_lifestyle_agent_node(self, state: MultiAgentCoachState) -> MultiAgentCoachState:
        """Node 4: Behavioral Goals & Chrono-Scheduling Agent."""
        t0 = time.time()
        goals = UserGoals(**state["user_goals"])
        readiness = ReadinessAssessment(**state["readiness"])
        schedule_items = self.chrono_engine.generate_schedule(readiness=readiness, goals=goals)
        state["chrono_schedule"] = [item.model_dump() for item in schedule_items]
        state["execution_trace"].append({
            "agent": "ChronoScheduleEngine",
            "action": "generate_circadian_timetable",
            "duration_ms": round((time.time() - t0) * 1000, 2),
            "schedule_touchpoints": len(schedule_items)
        })
        return state

    def clinical_evidence_node(self, state: MultiAgentCoachState) -> MultiAgentCoachState:
        """Node 5: Clinical Safety & Evidence Specialist (Hybrid RAG)."""
        t0 = time.time()
        evidence = self.evidence_specialist.run("autonomic recovery deep sleep circadian timing and exercise protocols")
        state["rag_citations"] = evidence["rag_results"]
        state["clinical_disclaimer"] = evidence["disclaimer"]
        state["execution_trace"].append({
            "agent": "ClinicalEvidenceSpecialist",
            "action": "hybrid_rag_evidence_retrieval",
            "duration_ms": round((time.time() - t0) * 1000, 2),
            "citations_retrieved": len(evidence["rag_results"])
        })
        return state

    def lead_orchestrator_node(self, state: MultiAgentCoachState) -> MultiAgentCoachState:
        """Node 6: Master Health Orchestrator (Synthesis & Briefing)."""
        t0 = time.time()
        r = state["readiness"]
        telemetry = state["telemetry_summary"]
        recent_sleep = telemetry.get("recent_sleep") or {}
        recent_hrv = telemetry.get("recent_hrv") or {}
        goals = state["user_goals"]
        schedule = state["chrono_schedule"]

        # Date of latest measurement
        latest_date = recent_sleep.get("date") or "Latest Night"

        # Build Schedule Markdown Table
        table_rows = []
        for s in schedule:
            table_rows.append(f"| **{s['time_window']}** | **{s['activity_title']}** | {s['physiological_purpose']} |")
        schedule_table = (
            "| Time Window | Chrono-Action & Goal | Physiological Rationale |\n"
            "| :--- | :--- | :--- |\n" +
            "\n".join(table_rows)
        )

        briefing = f"""### 🌅 Clinical & Lifestyle Daily Prescription: Physician-Coach Briefing

#### 1. Overnight Physiological Recovery Analysis
- **Sleep Architecture:** Recorded **{recent_sleep.get('total_sleep_hours', 0)} hours** of total sleep on {latest_date} [Metric: {latest_date}].
  - **N3 Slow-Wave Deep Sleep:** **{recent_sleep.get('deep_sleep_min', 0)} min** ({recent_sleep.get('deep_sleep_pct', 0)}% of sleep window) — vital for somatic tissue restoration and cellular growth hormone secretion [Source: sleep_architecture.md].
  - **REM Sleep:** **{recent_sleep.get('rem_sleep_min', 0)} min** ({recent_sleep.get('rem_sleep_pct', 0)}%) — supports cognitive integration and emotional memory consolidation [Source: sleep_architecture.md].
- **Autonomic Nervous System Status:** Nocturnal HRV (RMSSD) registered at **{recent_hrv.get('hrv_rmssd_ms', 0)} ms** with a resting heart rate of **{recent_hrv.get('resting_hr_bpm', 0)} bpm** [Metric: {latest_date}].
  - **Autonomic Assessment:** {r['ans_balance']}.

#### 2. Today's Physiological Readiness & Energy Budget
- **Composite Readiness Score:** **{r['readiness_score']} / 100** ({r['recovery_tier']})
- **Active Energy Expenditure Budget:** **Target ~{r['energy_budget_kcal']} active kcal**
- **Exercise Prescription:** {r['recovery_tier'].split('(')[0].strip()} mode. Tailor your {goals.get('workout_preference', 'workout')} session to avoid exceeding your physiological recovery capacity [Source: recovery_protocols.md].

#### 3. Actionable Chronobiological Itinerary (Bedtime Goal: {goals.get('bedtime_target', '22:00')} – Wake: {goals.get('wake_target', '06:00')})
{schedule_table}

---
*Notice: Wearable telemetry reflects physiological lifestyle trends and is not a substitute for clinical medical diagnosis. Consult a physician for medical conditions.*
"""
        state["synthesized_briefing"] = briefing
        state["structured_prescription"] = {
            "date": latest_date,
            "readiness_score": r["readiness_score"],
            "recovery_tier": r["recovery_tier"],
            "energy_budget_kcal": r["energy_budget_kcal"],
            "ans_balance": r["ans_balance"],
            "schedule": schedule
        }

        state["execution_trace"].append({
            "agent": "LeadHealthOrchestrator",
            "action": "synthesize_multidisciplinary_briefing",
            "duration_ms": round((time.time() - t0) * 1000, 2)
        })
        return state

    def run(self, prompt: str = "Daily morning briefing", user_goals: Optional[Dict[str, Any]] = None) -> MultiAgentCoachState:
        """Executes the full multi-agent state graph."""
        start_time = time.time()

        default_goals = {
            "bedtime_target": "22:00",
            "wake_target": "06:00",
            "workout_preference": "Resistance Training / HIIT",
            "caffeine_habit": True,
            "meal_fasting_hours": 3.0
        }
        if user_goals:
            default_goals.update(user_goals)

        initial_state: MultiAgentCoachState = {
            "original_prompt": prompt,
            "scrubbed_prompt": "",
            "pii_redactions": {},
            "user_goals": default_goals,
            "telemetry_summary": {},
            "anomalies_detected": [],
            "mcp_tool_logs": [],
            "readiness": None,
            "chrono_schedule": [],
            "rag_citations": [],
            "clinical_disclaimer": "",
            "synthesized_briefing": "",
            "structured_prescription": None,
            "execution_trace": [],
            "total_latency_ms": 0.0
        }

        # 1. Scrub PII
        state = self.scrub_pii_node(initial_state)

        # 2. Check clinical diagnosis refusal on prompt
        if self.validator.check_clinical_diagnosis_intent(prompt):
            state["synthesized_briefing"] = OutputValidator.STANDARD_REFUSAL_MESSAGE
            state["total_latency_ms"] = round((time.time() - start_time) * 1000, 2)
            return state

        # 3. Telemetry Agent (FastMCP)
        state = self.telemetry_agent_node(state)

        # 4. Readiness & Energy Budget Agent
        state = self.readiness_agent_node(state)

        # 5. Chrono-Scheduler Agent
        state = self.chrono_lifestyle_agent_node(state)

        # 6. Clinical Evidence Agent (Hybrid RAG)
        state = self.clinical_evidence_node(state)

        # 7. Lead Orchestrator Synthesis
        state = self.lead_orchestrator_node(state)

        state["total_latency_ms"] = round((time.time() - start_time) * 1000, 2)
        return state


def run_standalone_test():
    print("=" * 80)
    print(" TESTING MULTI-AGENT CLINICAL & LIFESTYLE DECISION-SUPPORT COACH")
    print("=" * 80)

    coach = MultiAgentHealthCoach()
    goals = {
        "bedtime_target": "22:00",
        "wake_target": "06:00",
        "workout_preference": "Strength & Conditioning"
    }

    result = coach.run("Good morning! Give me my daily lifestyle, energy budget, and schedule prescription.", user_goals=goals)

    print("\n[MULTI-AGENT EXECUTION TRACE]")
    for step in result["execution_trace"]:
        print(f"  * [{step['agent']}] -> {step['action']} ({step['duration_ms']} ms)")

    print(f"\nTotal Multi-Agent Latency: {result['total_latency_ms']} ms")
    print("\n" + "=" * 80)
    print(result["synthesized_briefing"])
    print("=" * 80)


if __name__ == "__main__":
    run_standalone_test()
