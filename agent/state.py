"""
agent/state.py
TypedDict schemas defining LangGraph state for both the base query pipeline
and the advanced Multi-Agent Clinical & Lifestyle Decision-Support Coach.
"""

from typing import TypedDict, List, Dict, Any, Optional
from pydantic import BaseModel, Field


class UserGoals(BaseModel):
    bedtime_target: str = Field(default="22:00", description="Target bedtime in HH:MM (24-hour format)")
    wake_target: str = Field(default="06:00", description="Target wake time in HH:MM (24-hour format)")
    workout_preference: str = Field(default="General Fitness / Resistance Training", description="Target daily exercise style")
    caffeine_habit: bool = Field(default=True, description="Whether the user consumes caffeinated beverages")
    meal_fasting_hours: float = Field(default=3.0, description="Target fasting hours before bedtime")


class ScheduleItem(BaseModel):
    time_window: str = Field(description="Time interval, e.g. '07:00 – 07:30'")
    activity_title: str = Field(description="Action name, e.g. 'Morning Circadian Sun Exposure'")
    physiological_purpose: str = Field(description="Why this is recommended based on chronobiology and recovery state")
    category: str = Field(description="'circadian', 'nutrition', 'training', 'wind_down'")


class ReadinessAssessment(BaseModel):
    readiness_score: int = Field(description="0-100 composite readiness score")
    recovery_tier: str = Field(description="'Optimal Strain', 'Moderate Capacity', or 'Active Recovery'")
    energy_budget_kcal: int = Field(description="Recommended active caloric expenditure ceiling")
    ans_balance: str = Field(description="Autonomic nervous system balance status ('Parasympathetic Dominant', 'Balanced', 'Sympathetic Strain')")
    deep_sleep_ratio: float = Field(description="Ratio of N3 deep sleep to total sleep")
    rhr_delta_bpm: float = Field(description="Resting HR deviation from baseline")
    hrv_rmssd_z: float = Field(description="Z-score deviation of RMSSD")


class AgentState(TypedDict):
    # User input & scrubbed query
    original_query: str
    scrubbed_query: str
    pii_redactions: Dict[str, List[str]]

    # Routing
    intent: str               # 'lookup', 'reasoning', 'clinical_refusal'
    model_tier: str           # 'FAST_MODEL' or 'REASONING_MODEL'

    # MCP telemetry context
    tool_calls: List[str]
    telemetry_data: Dict[str, Any]

    # Hybrid RAG context
    rag_sources: List[Dict[str, Any]]

    # Output & metrics
    raw_answer: str
    final_response: Optional[Dict[str, Any]]
    latency_ms: float
    error: Optional[str]


class MultiAgentCoachState(TypedDict):
    # User input & goals
    original_prompt: str
    scrubbed_prompt: str
    pii_redactions: Dict[str, List[str]]
    user_goals: Dict[str, Any]

    # Agent 1: Telemetry Specialist (FastMCP)
    telemetry_summary: Dict[str, Any]
    anomalies_detected: List[Dict[str, Any]]
    mcp_tool_logs: List[str]

    # Agent 2: Readiness & Energy Management Specialist
    readiness: Optional[Dict[str, Any]]

    # Agent 3: Behavioral Goals & Chrono-Scheduler
    chrono_schedule: List[Dict[str, Any]]

    # Agent 4: Clinical Safety & Evidence Specialist (Hybrid RAG)
    rag_citations: List[Dict[str, Any]]
    clinical_disclaimer: str

    # Agent 5: Master Health Orchestrator (Synthesis)
    synthesized_briefing: str
    structured_prescription: Optional[Dict[str, Any]]
    execution_trace: List[Dict[str, Any]]
    total_latency_ms: float
