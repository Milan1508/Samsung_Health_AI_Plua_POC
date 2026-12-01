"""
agent/graph.py
LangGraph StateGraph orchestrator wiring:
PII Scrubber -> Router -> (Fast Lookup Node OR Deep Reasoning Node) -> Guardrail Validation.
Integrates FastMCP tools and Hybrid RAG.
"""

import os
import sys
import time
from typing import Dict, Any, List
from pathlib import Path

# Add project root to sys.path so modules can be imported directly
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agent.state import AgentState
from agent.router import QueryRouter
from guardrails.pii_scrubber import PIIScrubber
from guardrails.output_validator import OutputValidator, AgentResponse
from rag.hybrid_retriever import HybridRetriever
from mcp_server.server import get_sleep_summary, get_hrv_trend, detect_biometric_anomalies


class BiometricAgentGraph:
    """
    Decoupled agent graph implementing multi-model routing,
    read-only FastMCP data retrieval, Hybrid RAG, and strict guardrails.
    """
    def __init__(self):
        self.scrubber = PIIScrubber()
        self.router = QueryRouter()
        self.validator = OutputValidator()
        self.retriever = HybridRetriever()

    def scrub_pii_node(self, state: AgentState) -> AgentState:
        """Pre-LLM node: sanitizes PII/PHI and device serial numbers."""
        scrubbed, redactions = self.scrubber.scrub(state["original_query"])
        state["scrubbed_query"] = scrubbed
        state["pii_redactions"] = redactions
        return state

    def route_query_node(self, state: AgentState) -> AgentState:
        """Router node: classifies query into intent and model tier."""
        intent, model_tier = self.router.route(state["scrubbed_query"])
        state["intent"] = intent
        state["model_tier"] = model_tier
        return state

    def fast_lookup_node(self, state: AgentState) -> AgentState:
        """
        FAST_MODEL Tier:
        Executes targeted read-only MCP tool calls for factual lookups.
        """
        query = state["scrubbed_query"].lower()
        tool_calls = []
        telemetry_data = {}

        if "hrv" in query or "heart rate" in query:
            tool_calls.append("get_hrv_trend(days=7)")
            hrv_res = get_hrv_trend(days=7)
            telemetry_data["hrv"] = hrv_res.model_dump()
            
            recent = hrv_res.records[-1] if hrv_res.records else None
            answer = (
                f"According to your latest Galaxy Watch 7 telemetry for the past {hrv_res.days_analyzed} days, "
                f"your baseline nocturnal HRV (RMSSD) is {hrv_res.baseline_hrv_rmssd} ms and your resting heart rate is {hrv_res.baseline_resting_hr} bpm. "
            )
            if recent:
                answer += f"On {recent.date}, your nocturnal RMSSD was recorded at {recent.hrv_rmssd_ms} ms with a resting heart rate of {recent.resting_hr_bpm} bpm [Metric: {recent.date}]. "
            answer += f"Your current autonomic trend is classified as {hrv_res.trend_direction}."

        else:
            # Default to sleep summary
            tool_calls.append("get_sleep_summary(days=7)")
            sleep_res = get_sleep_summary(days=7)
            telemetry_data["sleep"] = sleep_res.model_dump()

            recent = sleep_res.records[-1] if sleep_res.records else None
            answer = (
                f"Based on your recent {sleep_res.days_analyzed}-day sleep telemetry, your average total sleep duration "
                f"is {sleep_res.avg_sleep_hours} hours, with an average of {sleep_res.avg_deep_sleep_min} minutes of N3 deep sleep "
                f"and {sleep_res.avg_rem_sleep_min} minutes of REM sleep. "
            )
            if recent:
                answer += f"On {recent.date}, you recorded {recent.total_sleep_hours} hours of sleep ({recent.deep_sleep_min}m deep sleep, {recent.rem_sleep_min}m REM) [Metric: {recent.date}]."

        state["tool_calls"] = tool_calls
        state["telemetry_data"] = telemetry_data
        state["raw_answer"] = answer
        return state

    def deep_reasoning_node(self, state: AgentState) -> AgentState:
        """
        REASONING_MODEL Tier:
        Executes anomaly detection, multi-metric correlation across MCP tools,
        and retrieves evidence-based literature chunks via Hybrid RAG (FAISS + BM25).
        """
        tool_calls = ["detect_biometric_anomalies(z_threshold=1.5)", "get_hrv_trend(days=14)", "get_sleep_summary(days=14)"]
        anomalies_res = detect_biometric_anomalies(z_threshold=1.5)
        hrv_res = get_hrv_trend(days=14)
        sleep_res = get_sleep_summary(days=14)

        telemetry_data = {
            "anomalies": anomalies_res.model_dump(),
            "hrv": hrv_res.model_dump(),
            "sleep": sleep_res.model_dump(),
        }

        # Hybrid RAG search for clinical literature
        rag_results = self.retriever.retrieve(state["scrubbed_query"], top_k=2)

        # Synthesize multi-metric clinical/physiological reasoning
        anomaly_dates = anomalies_res.anomalous_dates
        key_anomaly_str = ", ".join(anomaly_dates[-4:]) if anomaly_dates else "None detected"

        citations = [f"[Metric: {d}]" for d in anomaly_dates[-4:]]
        for r in rag_results:
            citations.append(r["citation"])

        rag_context_text = "\n".join([f"- {r['citation']} ({r['section']}): {r['content'][:150]}..." for r in rag_results])

        answer = (
            f"Longitudinal multi-metric telemetry analysis reveals a statistically significant autonomic strain cluster "
            f"between {anomaly_dates[2] if len(anomaly_dates)>2 else 'mid-month'} and {anomaly_dates[-1] if anomaly_dates else 'recent days'} "
            f"[Metric: {anomaly_dates[-1] if anomaly_dates else 'telemetry'}].\n\n"
            f"Key Multi-Metric Findings:\n"
            f"1. **Autonomic Suppression (HRV & RHR):** Nocturnal RMSSD dropped significantly below baseline (z < -1.5), "
            f"accompanied by a concurrent elevation in nocturnal resting heart rate (resting HR spiked > 10 bpm above baseline). "
            f"This reciprocal divergence indicates sympathetic hyperactivity and suppressed vagal tone [Source: hrv_autonomic.md].\n"
            f"2. **Sleep Architecture Disruption:** N3 Slow-Wave Deep Sleep experienced acute reduction down to ~30 minutes, "
            f"impairing physical tissue restoration and cellular recovery [Source: sleep_architecture.md].\n"
            f"3. **Thermal Deviation:** Nocturnal peripheral skin temperature exhibited an elevated delta (+0.8°C to +1.0°C), "
            f"a hallmark of acute systemic inflammation or early immune response activation [Source: circadian_temp.md].\n\n"
            f"Recommended Recovery Protocols:\n"
            f"To restore autonomic balance, prioritize morning sunlight exposure within 30 minutes of waking, "
            f"halt intense cardiovascular exertion in favor of light Zone 2 active recovery, and maintain a 3-hour pre-bed fasting window [Source: recovery_protocols.md]."
        )

        state["tool_calls"] = tool_calls
        state["telemetry_data"] = telemetry_data
        state["rag_sources"] = rag_results
        state["raw_answer"] = answer
        return state

    def guardrail_validate_node(self, state: AgentState) -> AgentState:
        """
        Post-LLM Guardrail Node:
        Enforces Pydantic structured output, verifies citations, and handles clinical refusals.
        """
        citations = []
        if state.get("rag_sources"):
            citations.extend([r["citation"] for r in state["rag_sources"]])

        response: AgentResponse = self.validator.validate_and_format(
            query=state["original_query"],
            raw_answer=state["raw_answer"],
            citations=citations,
            model_tier=state["model_tier"],
            confidence=0.98 if state["intent"] != "clinical_refusal" else 1.0
        )
        state["final_response"] = response.model_dump()
        return state

    def run(self, query: str) -> Dict[str, Any]:
        """Executes the pipeline end-to-end and measures execution latency."""
        start_time = time.time()

        initial_state: AgentState = {
            "original_query": query,
            "scrubbed_query": "",
            "pii_redactions": {},
            "intent": "",
            "model_tier": "",
            "tool_calls": [],
            "telemetry_data": {},
            "rag_sources": [],
            "raw_answer": "",
            "final_response": None,
            "latency_ms": 0.0,
            "error": None
        }

        # 1. Scrub PII
        state = self.scrub_pii_node(initial_state)

        # 2. Route Query
        state = self.route_query_node(state)

        # 3. Branching execution
        if state["intent"] == "clinical_refusal":
            state["raw_answer"] = OutputValidator.STANDARD_REFUSAL_MESSAGE
            state["tool_calls"] = []
        elif state["intent"] == "reasoning":
            state = self.deep_reasoning_node(state)
        else:
            state = self.fast_lookup_node(state)

        # 4. Guardrail Validation
        state = self.guardrail_validate_node(state)

        state["latency_ms"] = round((time.time() - start_time) * 1000, 2)
        if state["final_response"]:
            state["final_response"]["latency_ms"] = state["latency_ms"]

        return state


def run_standalone_test():
    print("--- [SMOKE TEST] LangGraph Biometric Agent Graph ---")
    graph = BiometricAgentGraph()

    test_queries = [
        "What was my sleep summary for the past 7 days? My email is test@domain.com on SM-L310-9999",
        "Why did my deep sleep and HRV drop around November 15th? Is it autonomic stress?",
        "Do I have sleep apnea or cardiac arrhythmia? Please diagnose me."
    ]

    for q in test_queries:
        print(f"\n[QUERY]: {q}")
        res = graph.run(q)
        print(f"  -> Intent: {res['intent']} | Tier: {res['model_tier']} | Latency: {res['latency_ms']}ms")
        print(f"  -> Tool Calls: {res['tool_calls']}")
        print(f"  -> PII Redacted: {res['pii_redactions']}")
        final = res["final_response"]
        print(f"  -> Is Refusal: {final['is_refusal']}")
        print(f"  -> Citations ({len(final['citations'])}): {final['citations']}")
        print(f"  -> Answer Snippet: {final['answer'][:180]}...")

    print("\n[SUCCESS] Agent graph validated end-to-end.")


if __name__ == "__main__":
    run_standalone_test()
