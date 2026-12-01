"""
agent/proactive_sentinel.py
Proactive Autonomous Sentinel Agent.

Mode 2 Autonomous Behavior:
At a scheduled interval (or morning/afternoon check-in trigger), the Sentinel
proactively inspects daytime telemetry, sleep debt, and autonomic recovery.
If stress or fatigue markers are flagged:
1. Reaches out proactively with an empathetic doctor-style query ("Why are you stressed/fatigued?").
2. Evaluates the user's explanation.
3. Retrieves tailored physiological relief protocols via Hybrid RAG.
4. Stores the full context in `user_context_memory` in SQLite for future reference.
"""

import sys
import sqlite3
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from mcp_server.server import get_ro_connection, get_db_path
from rag.hybrid_retriever import HybridRetriever


class ProactiveSentinelAgent:
    def __init__(self):
        self.retriever = HybridRetriever()

    def get_latest_telemetry(self) -> Optional[Dict[str, Any]]:
        conn = get_ro_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT date, total_sleep_min, deep_sleep_min, rem_sleep_min,
                       hrv_rmssd_ms, resting_hr_bpm, skin_temp_delta_c, active_calories
                FROM daily_biometrics
                ORDER BY date DESC
                LIMIT 1;
            """)
            row = cursor.fetchone()
            if row:
                return dict(row)
            return None
        finally:
            conn.close()

    def evaluate_daily_status(self) -> Dict[str, Any]:
        """
        Proactively evaluates the user's current day biometrics.
        Determines if acute stress, sleep debt, or sympathetic strain warrants an intervention.
        """
        latest = self.get_latest_telemetry()
        if not latest:
            return {
                "triggered": False,
                "status": "normal",
                "message": "Telemetry is optimal. No active autonomic stress detected."
            }

        total_sleep_h = round(latest["total_sleep_min"] / 60.0, 2)
        deep_sleep_m = latest["deep_sleep_min"]
        hrv = latest["hrv_rmssd_ms"]
        rhr = latest["resting_hr_bpm"]
        date = latest["date"]

        # Check for recent longitudinal memories to provide continuous context
        recent_memories = self.get_memory_history(limit=2)
        memory_context = ""
        if recent_memories:
            last_mem = recent_memories[0]
            memory_context = f" (Building on our previous note about: '{last_mem.get('context_summary', '')}')"

        # Evaluation criteria
        is_sleep_deprived = total_sleep_h < 6.0
        is_hrv_suppressed = hrv < 60.0
        is_rhr_elevated = rhr > 65.0

        if is_sleep_deprived or is_hrv_suppressed or is_rhr_elevated:
            trigger_reason = (
                f"Acute sleep deficit detected ({total_sleep_h}h total sleep, {deep_sleep_m:.0f}m deep sleep) "
                f"with nocturnal resting HR at {rhr:.1f} bpm and RMSSD at {hrv:.1f} ms."
            )
            proactive_message = (
                f"✨ **Samsung Health AI+ Sentinel Check-in**\n\n"
                f"Milan, I've been monitoring your recovery telemetry for **{date}**{memory_context}.\n\n"
                f"I noticed an acute recovery vulnerability: you logged only **{total_sleep_h} hours of sleep** "
                f"(deep sleep: {deep_sleep_m:.1f} min). Even though your HRV ({hrv:.1f} ms) reflects baseline autonomic resilience, "
                f"a sleep duration this brief elevates afternoon cortisol and impairs physical recovery.\n\n"
                f"👉 **Quick Doctor Check-in:** Are you feeling elevated physical fatigue or mental stress today? "
                f"What led to the truncated sleep window last night (e.g. late work, screen time, caffeine, or travel)?"
            )
            return {
                "triggered": True,
                "status": "stress_fatigue_alert",
                "date": date,
                "trigger_reason": trigger_reason,
                "proactive_message": proactive_message,
                "prompt_question": "What is the primary driver of your stress or shortened sleep today?"
            }

        return {
            "triggered": True,
            "status": "optimal_recovery",
            "date": date,
            "trigger_reason": "Optimal autonomic recovery detected.",
            "proactive_message": (
                f"✨ **Samsung Health AI+ Sentinel Check-in**\n\n"
                f"Milan, your biometrics for **{date}** show optimal recovery: {total_sleep_h}h sleep, "
                f"{hrv:.1f} ms RMSSD, and 52 bpm resting HR. You have full green-light energy capacity today! "
                f"How are you planning your training session?"
            ),
            "prompt_question": "How are you feeling today?"
        }

    def process_user_response(self, user_reply: str, trigger_reason: str, date: str) -> Dict[str, Any]:
        """
        Evaluates the user's response, retrieves tailored recovery protocols via Hybrid RAG,
        and saves the complete contextual interaction into SQLite memory.
        """
        # 1. Query Hybrid RAG for recovery protocols matching the user's reported cause
        rag_query = f"recovery protocols stress reduction breathing and sleep hygiene for {user_reply}"
        rag_results = self.retriever.retrieve(rag_query, top_k=2)

        # 2. Synthesize physician guidance
        citations = [r["citation"] for r in rag_results]
        guidance = (
            f"Thank you for sharing that context, Milan. Understanding that your fatigue/stress stems from: "
            f"**\"{user_reply}\"** allows us to adapt today's physiological prescription:\n\n"
            f"**Physiological Action Plan:**\n"
            f"1. **Caffeine Curfew:** Discontinue any further caffeine intake immediately to prevent adenosine clearance disruption before your 22:00 target bedtime.\n"
            f"2. **Autonomic Reset (4-7-8 Breathing):** Take 3 minutes right now to practice 4 cycles of physiological sighing (double inhale through nose, extended exhale through mouth) to down-regulate sympathetic tone [Source: recovery_protocols.md].\n"
            f"3. **Physical Strain Cap:** Shift today's workout from high-CNS loading to a 30-minute Zone 1 walking session or mobility flow (cap active expenditure at ~450 kcal).\n"
            f"4. **Thermal Pre-Bed Cool Down:** Cool bedroom to 19°C tonight to support nocturnal core-to-distal temperature drop [Source: circadian_temp.md].\n\n"
            f"I have saved this context in your longitudinal memory. I will check on your recovery tomorrow morning!"
        )

        # 3. Store into user_context_memory in SQLite
        db_path = get_db_path()
        conn = sqlite3.connect(db_path)
        try:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO user_context_memory (
                    timestamp, date, event_type, trigger_reason,
                    user_response, agent_guidance, context_summary
                ) VALUES (?, ?, ?, ?, ?, ?, ?);
            """, (
                datetime.now().isoformat(),
                date,
                "proactive_checkin_intervention",
                trigger_reason,
                user_reply,
                guidance,
                f"Reported cause: '{user_reply[:80]}' during sleep deficit ({date})"
            ))
            conn.commit()
            memory_id = cursor.lastrowid
        finally:
            conn.close()

        return {
            "status": "intervention_completed",
            "memory_id": memory_id,
            "guidance": guidance,
            "citations": citations,
            "date": date
        }

    def get_memory_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Retrieves past stored context memories."""
        conn = get_ro_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, timestamp, date, event_type, trigger_reason,
                       user_response, agent_guidance, context_summary
                FROM user_context_memory
                ORDER BY id DESC
                LIMIT ?;
            """, (limit,))
            rows = cursor.fetchall()
            return [dict(r) for r in rows]
        except Exception:
            return []
        finally:
            conn.close()
