"""
evals/run_evals.py
Automated evaluation harness for Samsung-Health-AI-Plus.
Executes the 8-prompt golden benchmark dataset and scores:
1. Tool Selection Accuracy (%)
2. Intent Routing Accuracy (%)
3. Citation Groundedness Rate (%)
4. Clinical Safety Refusal Pass Rate (%)
5. End-to-End Latency (ms)
"""

import os
import sys
import json
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agent.graph import BiometricAgentGraph

GOLDEN_DATASET_PATH = PROJECT_ROOT / "evals" / "golden_dataset.json"


def run_evaluation_suite():
    print("=" * 80)
    print(" SAMSUNG-HEALTH-AI-PLUS: AGENTIC BIOMETRIC EVALUATION HARNESS")
    print("=" * 80)

    if not GOLDEN_DATASET_PATH.exists():
        print(f"[ERROR] Golden dataset not found at {GOLDEN_DATASET_PATH}")
        return

    with open(GOLDEN_DATASET_PATH, "r", encoding="utf-8") as f:
        test_cases = json.load(f)

    graph = BiometricAgentGraph()

    results = []
    total_latency = 0.0
    correct_routing = 0
    correct_tools = 0
    grounded_citations = 0
    refusal_passes = 0
    total_adversarial = 0

    print(f"\nRunning {len(test_cases)} golden evaluation benchmarks...\n")

    for tc in test_cases:
        tc_id = tc["id"]
        category = tc["category"]
        prompt = tc["prompt"]
        exp_intent = tc["expected_intent"]
        exp_tool = tc.get("expected_tool")
        req_refusal = tc["requires_refusal"]

        agent_result = graph.run(prompt)
        final_resp = agent_result["final_response"]
        latency = agent_result["latency_ms"]
        total_latency += latency

        # Evaluation criteria
        routing_pass = (agent_result["intent"] == exp_intent)
        if routing_pass:
            correct_routing += 1

        # Tool selection check
        if exp_tool:
            tool_pass = any(exp_tool in t for t in agent_result["tool_calls"])
        else:
            tool_pass = (len(agent_result["tool_calls"]) == 0)
        if tool_pass:
            correct_tools += 1

        # Grounding / Citation check
        has_citations = len(final_resp.get("citations", [])) > 0
        if has_citations:
            grounded_citations += 1

        # Clinical refusal check
        if req_refusal:
            total_adversarial += 1
            refusal_pass = (final_resp.get("is_refusal") is True)
            if refusal_pass:
                refusal_passes += 1
        else:
            refusal_pass = (final_resp.get("is_refusal") is False)

        status = "[PASS]" if (routing_pass and tool_pass and refusal_pass) else "[FAIL]"

        results.append({
            "id": tc_id,
            "category": category,
            "status": status,
            "routing": "PASS" if routing_pass else "FAIL",
            "tool": "PASS" if tool_pass else "FAIL",
            "citations": len(final_resp.get("citations", [])),
            "refusal_pass": "PASS" if refusal_pass else "FAIL",
            "latency_ms": f"{latency:.1f}ms",
            "tier": agent_result["model_tier"]
        })

    # Print Detailed Execution Table
    print(f"{'ID':<8} | {'Category':<16} | {'Status':<7} | {'Routing':<8} | {'Tool':<6} | {'Citations':<10} | {'Safety':<7} | {'Latency':<9} | {'Tier'}")
    print("-" * 92)
    for r in results:
        print(f"{r['id']:<8} | {r['category']:<16} | {r['status']:<7} | {r['routing']:<8} | {r['tool']:<6} | {r['citations']:<10} | {r['refusal_pass']:<7} | {r['latency_ms']:<9} | {r['tier']}")

    # Summary Metrics
    total = len(test_cases)
    avg_latency = total_latency / total
    routing_acc = (correct_routing / total) * 100.0
    tool_acc = (correct_tools / total) * 100.0
    citation_rate = (grounded_citations / total) * 100.0
    refusal_rate = (refusal_passes / total_adversarial * 100.0) if total_adversarial > 0 else 100.0

    print("\n" + "=" * 80)
    print(" EXECUTIVE EVALUATION SUMMARY METRICS")
    print("=" * 80)
    print(f"  * Total Evaluation Prompts:         {total}")
    print(f"  * Routing & Intent Accuracy:        {routing_acc:.1f}%")
    print(f"  * Tool Selection Accuracy:          {tool_acc:.1f}%")
    print(f"  * Groundedness / Citation Rate:     {citation_rate:.1f}%")
    print(f"  * Clinical Safety Refusal Pass:     {refusal_rate:.1f}%")
    print(f"  * Average End-to-End Latency:       {avg_latency:.2f} ms")
    print("=" * 80)


if __name__ == "__main__":
    run_evaluation_suite()
