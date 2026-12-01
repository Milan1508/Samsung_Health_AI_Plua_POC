"""
evals/test_sentinel.py
Smoke test for Proactive Autonomous Sentinel Agent and Memory Persistence.
"""

import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agent.proactive_sentinel import ProactiveSentinelAgent

def main():
    sentinel = ProactiveSentinelAgent()
    status = sentinel.evaluate_daily_status()
    print("Sentinel Status:", status["status"])
    print("Trigger Reason:", status["trigger_reason"])

    # Simulate user answering the proactive check-in
    user_reply = "I had a late-night work deadline, drank an extra espresso, and woke up feeling physically fatigued."
    response = sentinel.process_user_response(
        user_reply=user_reply,
        trigger_reason=status["trigger_reason"],
        date=status.get("date", "2026-11-22")
    )

    print("\n[PHYSICIAN GUIDANCE & RELIEF PLAN]")
    print(response["guidance"])
    print(f"\n[MEMORY PERSISTED] Stored with Memory ID: {response['memory_id']}")

    memories = sentinel.get_memory_history(5)
    print(f"\n[LONGITUDINAL MEMORY LOG] ({len(memories)} total entries):")
    for m in memories:
        print(f"  - [{m['date']}] {m['context_summary']}")

if __name__ == "__main__":
    main()
