"""
agent/specialists.py
Specialist Agent Engines for the Multi-Agent Clinical & Lifestyle Decision-Support Coach.

Specialists:
1. TelemetrySpecialist: Interfaces with FastMCP tools (sleep, HRV, resting HR, anomalies).
2. ReadinessEngine: Computes composite 0-100 Readiness Score and Energy Budget.
3. ChronoScheduleEngine: Computes personalized circadian timetable tailored to bedtime/wake goals.
4. ClinicalEvidenceSpecialist: Retrieves Hybrid RAG evidence and enforces FDA SaMD boundaries.
"""

import sys
from pathlib import Path
from typing import Dict, Any, List
from datetime import datetime, timedelta

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agent.state import UserGoals, ScheduleItem, ReadinessAssessment
from mcp_server.server import get_sleep_summary, get_hrv_trend, detect_biometric_anomalies
from rag.hybrid_retriever import HybridRetriever


class TelemetrySpecialist:
    """
    Agent 1: Biometric Telemetry Specialist.
    Retrieves and formats real longitudinal telemetry from the FastMCP server.
    """
    def __init__(self):
        pass

    def run(self) -> Dict[str, Any]:
        sleep_summary = get_sleep_summary(days=7)
        hrv_trend = get_hrv_trend(days=14)
        anomalies = detect_biometric_anomalies(z_threshold=1.5)

        recent_sleep = sleep_summary.records[-1] if sleep_summary.records else None
        recent_hrv = hrv_trend.records[-1] if hrv_trend.records else None

        tool_logs = [
            f"get_sleep_summary(days=7) -> {sleep_summary.days_analyzed} records",
            f"get_hrv_trend(days=14) -> baseline HRV {hrv_trend.baseline_hrv_rmssd}ms, RHR {hrv_trend.baseline_resting_hr}bpm",
            f"detect_biometric_anomalies(z_threshold=1.5) -> {anomalies.total_anomalies} flagged events"
        ]

        return {
            "sleep_summary": sleep_summary.model_dump(),
            "hrv_trend": hrv_trend.model_dump(),
            "anomalies": anomalies.model_dump(),
            "recent_sleep": recent_sleep.model_dump() if recent_sleep else None,
            "recent_hrv": recent_hrv.model_dump() if recent_hrv else None,
            "tool_logs": tool_logs
        }


class ReadinessEngine:
    """
    Agent 2: Physiological Readiness & Energy Management Specialist.
    Synthesizes autonomic reserve (HRV RMSSD), Slow-Wave N3 deep sleep restoration,
    and nocturnal resting heart rate into a 0-100 Readiness Score and Energy Budget.
    """
    def compute_readiness(self, telemetry: Dict[str, Any], user_goals: UserGoals) -> ReadinessAssessment:
        recent_sleep = telemetry.get("recent_sleep") or {}
        recent_hrv = telemetry.get("recent_hrv") or {}
        hrv_meta = telemetry.get("hrv_trend") or {}
        sleep_meta = telemetry.get("sleep_summary") or {}

        # 1. Total sleep ratio (relative to 8.0 hours target)
        total_hours = recent_sleep.get("total_sleep_hours", 7.0)
        sleep_ratio = min(1.0, total_hours / 8.0)
        sleep_score_pts = sleep_ratio * 35.0  # Max 35 pts

        # 2. Deep sleep ratio (N3 Slow-Wave restoration)
        deep_min = recent_sleep.get("deep_sleep_min", 60.0)
        deep_target = 75.0  # healthy adult target ~75 mins
        deep_ratio = min(1.2, deep_min / deep_target)
        deep_score_pts = min(25.0, deep_ratio * 25.0)  # Max 25 pts

        # 3. Autonomic HRV RMSSD component
        observed_hrv = recent_hrv.get("hrv_rmssd_ms", 60.0)
        baseline_hrv = hrv_meta.get("baseline_hrv_rmssd", 60.0) or 60.0
        hrv_delta_pct = (observed_hrv - baseline_hrv) / baseline_hrv
        if hrv_delta_pct >= 0.10:
            hrv_score_pts = 25.0
            ans_balance = "Parasympathetic Dominance (High Recovery)"
        elif hrv_delta_pct >= -0.10:
            hrv_score_pts = 20.0
            ans_balance = "Autonomously Balanced"
        else:
            hrv_score_pts = 10.0
            ans_balance = "Sympathetic Strain / Fatigue"

        # 4. Nocturnal Resting Heart Rate Dip
        observed_rhr = recent_hrv.get("resting_hr_bpm", 60.0)
        baseline_rhr = hrv_meta.get("baseline_resting_hr", 60.0) or 60.0
        rhr_delta = observed_rhr - baseline_rhr
        if rhr_delta <= -2.0:
            rhr_pts = 15.0  # healthy cardiovascular dip
        elif rhr_delta <= +2.0:
            rhr_pts = 12.0
        else:
            rhr_pts = 5.0   # elevated nocturnal cardiac workload

        raw_score = int(round(sleep_score_pts + deep_score_pts + hrv_score_pts + rhr_pts))
        final_score = max(15, min(99, raw_score))

        # Classify recovery tier and budget
        if final_score >= 82:
            tier = "Optimal Strain (High Recovery Capacity)"
            budget_kcal = 750
        elif final_score >= 65:
            tier = "Moderate Strain (Sustainable Capacity)"
            budget_kcal = 550
        else:
            tier = "Active Recovery (Autonomic Deload Required)"
            budget_kcal = 350

        return ReadinessAssessment(
            readiness_score=final_score,
            recovery_tier=tier,
            energy_budget_kcal=budget_kcal,
            ans_balance=ans_balance,
            deep_sleep_ratio=round((deep_min / (total_hours * 60)) * 100, 1) if total_hours > 0 else 0.0,
            rhr_delta_bpm=round(rhr_delta, 1),
            hrv_rmssd_z=round(hrv_delta_pct * 2.0, 2)
        )


class ChronoScheduleEngine:
    """
    Agent 3: Behavioral Goals & Chrono-Scheduling Specialist.
    Calculates exact circadian anchors tailored to user goals (e.g. 10:00 PM – 6:00 AM)
    and current physiological readiness.
    """
    def generate_schedule(self, readiness: ReadinessAssessment, goals: UserGoals) -> List[ScheduleItem]:
        bedtime_str = goals.bedtime_target
        wake_str = goals.wake_target

        try:
            wake_hour = int(wake_str.split(":")[0])
            wake_min = int(wake_str.split(":")[1])
        except Exception:
            wake_hour, wake_min = 6, 0

        try:
            bed_hour = int(bedtime_str.split(":")[0])
            bed_min = int(bedtime_str.split(":")[1])
        except Exception:
            bed_hour, bed_min = 22, 0

        # Construct chronobiological itinerary
        items: List[ScheduleItem] = []

        # 1. Morning Light Entrainment (15-45m post wake)
        wake_base_dt = datetime(2026, 1, 1, wake_hour, wake_min)
        w1_start_dt = wake_base_dt + timedelta(minutes=15)
        w1_end_dt = wake_base_dt + timedelta(minutes=45)
        items.append(ScheduleItem(
            time_window=f"{w1_start_dt.strftime('%H:%M')} – {w1_end_dt.strftime('%H:%M')}",
            activity_title="Outdoor Sunlight Viewing (Circadian Reset)",
            physiological_purpose="Triggers retinal melanopsin activation, setting the suprachiasmatic nucleus (SCN) circadian timer and initiating the 14-hour melatonin synthesis clock [Source: recovery_protocols.md].",
            category="circadian"
        ))

        # 2. Cortisol Awakening Deep Work Window (2h to 4.5h post wake)
        c_start_dt = wake_base_dt + timedelta(hours=2)
        c_end_dt = wake_base_dt + timedelta(hours=4, minutes=30)
        items.append(ScheduleItem(
            time_window=f"{c_start_dt.strftime('%H:%M')} – {c_end_dt.strftime('%H:%M')}",
            activity_title="Cognitive Peak & High-Focus Work Window",
            physiological_purpose="Capitalizes on natural post-awakening cortisol and dopamine synergy for demanding strategic reasoning and complex tasks.",
            category="productivity"
        ))

        # 3. Caffeine & Stimulant Curfew (10.5 hours before target sleep)
        bed_base_dt = datetime(2026, 1, 1, bed_hour, bed_min)
        caffeine_cutoff_dt = bed_base_dt - timedelta(hours=10, minutes=30)
        items.append(ScheduleItem(
            time_window=f"Strictly before {caffeine_cutoff_dt.strftime('%H:%M')}",
            activity_title="Caffeine & Stimulant Curfew",
            physiological_purpose=f"Ensures complete adenosine receptor clearance before your {bedtime_str} sleep target (caffeine biological half-life ~5-7 hours). Prevents sleep latency elongation and REM fragmentation.",
            category="nutrition"
        ))

        # 4. Physical Training Window (aligned with readiness tier)
        # Late afternoon (16:30 - 17:30) corresponds with circadian peak core body temperature & grip strength
        t_start = "16:30"
        t_end = "17:30"
        if readiness.readiness_score >= 80:
            training_title = f"High-Intensity Workout ({goals.workout_preference})"
            training_desc = f"Readiness is Optimal ({readiness.readiness_score}/100). Full green light for heavy strength or VO2 max training up to ~{readiness.energy_budget_kcal} active kcal."
        elif readiness.readiness_score >= 65:
            training_title = f"Moderate Conditioning / Hypertrophy ({goals.workout_preference})"
            training_desc = f"Readiness is Moderate ({readiness.readiness_score}/100). Prioritize Zone 2 aerobic base or moderate volume resistance (cap active burn ~{readiness.energy_budget_kcal} kcal)."
        else:
            training_title = "Active Recovery & Mobility Protocol"
            training_desc = f"Readiness is Low ({readiness.readiness_score}/100). Autonomic reserve is strained; substitute high-intensity training with low-heart-rate walking and joint mobility (cap ~{readiness.energy_budget_kcal} kcal)."

        items.append(ScheduleItem(
            time_window=f"{t_start} – {t_end}",
            activity_title=training_title,
            physiological_purpose=f"{training_desc} Aligns with circadian core body temperature and neuromuscular efficiency peak [Source: recovery_protocols.md].",
            category="training"
        ))

        # 5. Metabolic Dinner Cut-off (3 hours prior to sleep)
        dinner_cutoff_dt = bed_base_dt - timedelta(hours=goals.meal_fasting_hours)
        dinner_start_dt = dinner_cutoff_dt - timedelta(minutes=45)
        items.append(ScheduleItem(
            time_window=f"{dinner_start_dt.strftime('%H:%M')} – {dinner_cutoff_dt.strftime('%H:%M')}",
            activity_title="Final Caloric Intake Window (Dinner Cutoff)",
            physiological_purpose=f"Completing meals {goals.meal_fasting_hours}h before {bedtime_str} prevents nocturnal gastrointestinal thermogenesis and allows nocturnal resting heart rate to reach its circadian nadir [Source: circadian_temp.md].",
            category="nutrition"
        ))

        # 6. Digital & Thermal Wind-down (45 mins before sleep)
        wind_start_dt = bed_base_dt - timedelta(minutes=45)
        items.append(ScheduleItem(
            time_window=f"{wind_start_dt.strftime('%H:%M')} – {bedtime_str}",
            activity_title="Parasympathetic Down-Regulation & Room Cooling",
            physiological_purpose="Dim blue/ambient lighting to allow uninhibited pineal melatonin release. Cool bedroom to 18°C–20°C and practice 5 mins of 4-7-8 breathing to shift autonomic balance toward vagal rest [Source: sleep_architecture.md].",
            category="wind_down"
        ))

        # 7. Bedtime
        items.append(ScheduleItem(
            time_window=f"{bedtime_str} Sharp",
            activity_title=f"In-Bed Lights Out (Target Wake: {wake_str})",
            physiological_purpose="Ensures consistent 8.0-hour sleep opportunity window to anchor ultradian N3 slow-wave and REM sleep cycles [Source: sleep_architecture.md].",
            category="wind_down"
        ))

        return items


class ClinicalEvidenceSpecialist:
    """
    Agent 4: Clinical Safety & Evidence Specialist.
    Retrieves peer-reviewed mechanisms via Hybrid RAG (FAISS + BM25 with RRF)
    and enforces FDA SaMD regulatory boundaries.
    """
    def __init__(self):
        self.retriever = HybridRetriever()

    def run(self, query: str) -> Dict[str, Any]:
        results = self.retriever.retrieve(query, top_k=3)
        disclaimer = (
            "Regulatory Notice: This multi-agent decision-support briefing provides evidence-based physiological "
            "and lifestyle performance insights. It does not provide medical diagnoses, treatment prescriptions, "
            "or clinical disease management. Consult a licensed physician for clinical concerns."
        )
        return {
            "rag_results": results,
            "disclaimer": disclaimer
        }
