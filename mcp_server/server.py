"""
mcp_server/server.py
FastMCP Server exposing read-only biometric telemetry tools.
Strictly adheres to read-only SQLite URI (mode=ro).
"""

import json
import math
import os
import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional

from fastmcp import FastMCP

# Add project root to sys.path so schemas can be imported whether run directly or via module
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from mcp_server.schemas import (
    AnomalyDetectionResponse,
    AnomalyItem,
    CardioStressTrendResponse,
    DailyCardioStressRecord,
    DailyHRVRecord,
    DailyReadinessRecord,
    DailyReadinessSnapshotResponse,
    DailySleepRecord,
    GranularSleepRecord,
    HRVTrendResponse,
    HealthGoalItem,
    RecentUserContextResponse,
    SleepGoalsAndNapsResponse,
    SleepSummaryResponse,
    UserContextEntry,
    WorkoutHistoryResponse,
    WorkoutItem,
)

mcp = FastMCP("WearableTelemetry")


def get_db_path() -> str:
    default_path = PROJECT_ROOT / "data" / "telemetry.db"
    return os.environ.get("DATABASE_PATH", str(default_path))


def get_ro_connection() -> sqlite3.Connection:
    """
    Opens SQLite strictly in read-only URI mode.
    Ensures zero mutation capability from the agent or MCP server.
    """
    db_path = get_db_path()
    if not os.path.exists(db_path):
        raise FileNotFoundError(
            f"Telemetry database not found at {db_path}. "
            "Please place your Samsung Health export in data/samsung_export/ and run scripts/ingest_samsung_export.py."
        )
    
    # Format Windows/POSIX path for SQLite URI mode=ro
    abs_path = os.path.abspath(db_path).replace("\\", "/")
    uri = f"file:{abs_path}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    return conn


@mcp.tool()
def get_sleep_summary(days: int = 7) -> SleepSummaryResponse:
    """
    Retrieves chronological daily sleep duration and architecture (deep/N3 and REM sleep)
    for the most recent N days.
    
    Args:
        days: Number of recent days to summarize (default: 7, max: 30)
    """
    days = max(1, min(days, 30))
    conn = get_ro_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT date, total_sleep_min, deep_sleep_min, rem_sleep_min, sleep_score
            FROM daily_biometrics
            ORDER BY date DESC
            LIMIT ?;
        """, (days,))
        rows = cursor.fetchall()
        rows = list(reversed(rows))  # Return in chronological order
    finally:
        conn.close()

    if not rows:
        return SleepSummaryResponse(
            days_analyzed=0,
            records=[],
            avg_sleep_hours=0.0,
            avg_deep_sleep_min=0.0,
            avg_rem_sleep_min=0.0,
            avg_sleep_score=None,
            sleep_debt_flag=False,
        )

    records = []
    tot_sleep = 0.0
    tot_deep = 0.0
    tot_rem = 0.0
    tot_score = 0.0
    score_count = 0

    for r in rows:
        t_min = r["total_sleep_min"]
        d_min = r["deep_sleep_min"]
        rem_min = r["rem_sleep_min"]
        s_score = r["sleep_score"] if "sleep_score" in r.keys() else 0.0
        t_hrs = round(t_min / 60.0, 2)
        d_pct = round((d_min / t_min * 100.0), 1) if t_min > 0 else 0.0
        r_pct = round((rem_min / t_min * 100.0), 1) if t_min > 0 else 0.0

        tot_sleep += t_hrs
        tot_deep += d_min
        tot_rem += rem_min
        if s_score and s_score > 0:
            tot_score += s_score
            score_count += 1

        records.append(
            DailySleepRecord(
                date=r["date"],
                total_sleep_hours=t_hrs,
                deep_sleep_min=round(d_min, 1),
                rem_sleep_min=round(rem_min, 1),
                deep_sleep_pct=d_pct,
                rem_sleep_pct=r_pct,
                sleep_score=round(s_score, 0) if s_score > 0 else None,
            )
        )

    n = len(records)
    avg_sleep = round(tot_sleep / n, 2)
    avg_deep = round(tot_deep / n, 1)
    avg_rem = round(tot_rem / n, 1)
    avg_score = round(tot_score / score_count, 1) if score_count > 0 else None

    return SleepSummaryResponse(
        days_analyzed=n,
        records=records,
        avg_sleep_hours=avg_sleep,
        avg_deep_sleep_min=avg_deep,
        avg_rem_sleep_min=avg_rem,
        avg_sleep_score=avg_score,
        sleep_debt_flag=(avg_sleep < 7.0),
    )


@mcp.tool()
def get_hrv_trend(days: int = 14) -> HRVTrendResponse:
    """
    Retrieves chronological Heart Rate Variability (RMSSD in ms) and nocturnal resting heart rate (bpm)
    for the most recent N days to evaluate autonomic nervous system balance.
    
    Args:
        days: Number of recent days to inspect (default: 14, max: 30)
    """
    days = max(1, min(days, 30))
    conn = get_ro_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT date, hrv_rmssd_ms, resting_hr_bpm
            FROM daily_biometrics
            ORDER BY date DESC
            LIMIT ?;
        """, (days,))
        rows = cursor.fetchall()
        rows = list(reversed(rows))
    finally:
        conn.close()

    if not rows:
        return HRVTrendResponse(
            days_analyzed=0,
            records=[],
            baseline_hrv_rmssd=0.0,
            baseline_resting_hr=0.0,
            trend_direction="insufficient_data",
        )

    records = []
    tot_hrv = 0.0
    tot_rhr = 0.0
    for r in rows:
        h = r["hrv_rmssd_ms"]
        hr = r["resting_hr_bpm"]
        tot_hrv += h
        tot_rhr += hr
        records.append(
            DailyHRVRecord(
                date=r["date"],
                hrv_rmssd_ms=round(h, 1),
                resting_hr_bpm=round(hr, 1),
            )
        )

    n = len(records)
    avg_hrv = round(tot_hrv / n, 1)
    avg_rhr = round(tot_rhr / n, 1)

    # Calculate recent 3-day slope vs overall average
    recent_3 = records[-3:] if len(records) >= 3 else records
    recent_avg_hrv = sum(x.hrv_rmssd_ms for x in recent_3) / len(recent_3)

    if recent_avg_hrv < (avg_hrv * 0.85):
        trend = "suppressed"  # Sympathetic dominance / fatigue / stress
    elif recent_avg_hrv > (avg_hrv * 1.15):
        trend = "optimal"     # Parasympathetic recovery
    else:
        trend = "stable"

    return HRVTrendResponse(
        days_analyzed=n,
        records=records,
        baseline_hrv_rmssd=avg_hrv,
        baseline_resting_hr=avg_rhr,
        trend_direction=trend,
    )


@mcp.tool()
def detect_biometric_anomalies(z_threshold: float = 1.5, lookback_days: int = 30) -> AnomalyDetectionResponse:
    """
    Calculates z-scores for HRV, Resting HR, Deep Sleep, and Skin Temperature relative
    to full longitudinal baseline and flags anomalies in the recent lookback window.

    Args:
        z_threshold: Absolute z-score cutoff for anomaly detection (default: 1.5)
        lookback_days: Recent days to return anomaly events for (default: 30, max: 365)
    """
    lookback_days = max(1, min(lookback_days, 365))
    conn = get_ro_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT date, total_sleep_min, deep_sleep_min, rem_sleep_min,
                   hrv_rmssd_ms, resting_hr_bpm, skin_temp_delta_c
            FROM daily_biometrics
            ORDER BY date ASC;
        """)
        rows = cursor.fetchall()
    finally:
        conn.close()

    if not rows:
        return AnomalyDetectionResponse(
            z_threshold=z_threshold,
            total_anomalies=0,
            anomalous_dates=[],
            anomalies=[],
        )

    # Calculate mean and stdev across full history
    def calc_stats(values: List[float]):
        n = len(values)
        if n == 0:
            return 0.0, 1.0
        mean = sum(values) / n
        variance = sum((x - mean) ** 2 for x in values) / (n - 1) if n > 1 else 1.0
        return mean, math.sqrt(variance)

    mean_hrv, std_hrv = calc_stats([r["hrv_rmssd_ms"] for r in rows])
    mean_rhr, std_rhr = calc_stats([r["resting_hr_bpm"] for r in rows])
    mean_deep, std_deep = calc_stats([r["deep_sleep_min"] for r in rows])
    mean_temp, std_temp = calc_stats([r["skin_temp_delta_c"] for r in rows])

    anomalies: List[AnomalyItem] = []
    anomalous_dates_set = set()

    for r in rows[-lookback_days:]:
        d = r["date"]
        
        # 1. HRV RMSSD (depression is critical)
        z_hrv = (r["hrv_rmssd_ms"] - mean_hrv) / (std_hrv or 1.0)
        if abs(z_hrv) >= z_threshold:
            dir_str = "elevated" if z_hrv > 0 else "depressed"
            note = "High autonomic strain / sympathetic dominance" if z_hrv < 0 else "High parasympathetic recovery"
            anomalies.append(AnomalyItem(
                date=d, metric="hrv_rmssd_ms", observed_value=round(r["hrv_rmssd_ms"], 1),
                baseline_mean=round(mean_hrv, 1), baseline_std=round(std_hrv, 2),
                z_score=round(z_hrv, 2), direction=dir_str, clinical_note=note
            ))
            anomalous_dates_set.add(d)

        # 2. Resting Heart Rate (elevation is critical)
        z_rhr = (r["resting_hr_bpm"] - mean_rhr) / (std_rhr or 1.0)
        if abs(z_rhr) >= z_threshold:
            dir_str = "elevated" if z_rhr > 0 else "depressed"
            note = "Elevated nocturnal cardiovascular strain" if z_rhr > 0 else "Bradycardic nocturnal dip"
            anomalies.append(AnomalyItem(
                date=d, metric="resting_hr_bpm", observed_value=round(r["resting_hr_bpm"], 1),
                baseline_mean=round(mean_rhr, 1), baseline_std=round(std_rhr, 2),
                z_score=round(z_rhr, 2), direction=dir_str, clinical_note=note
            ))
            anomalous_dates_set.add(d)

        # 3. Deep Sleep Duration
        z_deep = (r["deep_sleep_min"] - mean_deep) / (std_deep or 1.0)
        if abs(z_deep) >= z_threshold:
            dir_str = "elevated" if z_deep > 0 else "depressed"
            note = "Impaired physical recovery & slow-wave consolidation" if z_deep < 0 else "Rebound slow-wave sleep"
            anomalies.append(AnomalyItem(
                date=d, metric="deep_sleep_min", observed_value=round(r["deep_sleep_min"], 1),
                baseline_mean=round(mean_deep, 1), baseline_std=round(std_deep, 2),
                z_score=round(z_deep, 2), direction=dir_str, clinical_note=note
            ))
            anomalous_dates_set.add(d)

        # 4. Nocturnal Skin Temperature Delta
        z_temp = (r["skin_temp_delta_c"] - mean_temp) / (std_temp or 1.0)
        if abs(z_temp) >= z_threshold:
            dir_str = "elevated" if z_temp > 0 else "depressed"
            note = "Thermogenic immune response or elevated ambient sleeping temp" if z_temp > 0 else "Significant cooling"
            anomalies.append(AnomalyItem(
                date=d, metric="skin_temp_delta_c", observed_value=round(r["skin_temp_delta_c"], 2),
                baseline_mean=round(mean_temp, 2), baseline_std=round(std_temp, 2),
                z_score=round(z_temp, 2), direction=dir_str, clinical_note=note
            ))
            anomalous_dates_set.add(d)

    return AnomalyDetectionResponse(
        z_threshold=z_threshold,
        total_anomalies=len(anomalies),
        anomalous_dates=sorted(list(anomalous_dates_set)),
        anomalies=anomalies,
    )


@mcp.tool()
def get_daily_readiness_snapshot(days: int = 7) -> DailyReadinessSnapshotResponse:
    """
    Retrieves recent Galaxy AI Energy Score, daily step count, active calories,
    and nocturnal SpO2 averages over the most recent N days.

    Args:
        days: Number of recent days to summarize (default: 7, max: 30)
    """
    days = max(1, min(days, 30))
    conn = get_ro_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT date, energy_score, step_count, active_calories, spo2_avg
            FROM daily_biometrics
            ORDER BY date DESC
            LIMIT ?;
        """, (days,))
        rows = list(reversed(cursor.fetchall()))
    finally:
        conn.close()

    if not rows:
        return DailyReadinessSnapshotResponse(
            days_analyzed=0,
            start_date=None,
            end_date=None,
            records=[],
            avg_energy_score=0.0,
            avg_step_count=0.0,
            avg_active_calories=0.0,
            avg_spo2_avg=0.0,
        )

    records = [
        DailyReadinessRecord(
            date=r["date"],
            energy_score=round(float(r["energy_score"]), 1),
            step_count=round(float(r["step_count"]), 0),
            active_calories=round(float(r["active_calories"]), 1),
            spo2_avg=round(float(r["spo2_avg"]), 1),
        )
        for r in rows
    ]
    n = len(records)
    return DailyReadinessSnapshotResponse(
        days_analyzed=n,
        start_date=records[0].date,
        end_date=records[-1].date,
        records=records,
        avg_energy_score=round(sum(x.energy_score for x in records) / n, 1),
        avg_step_count=round(sum(x.step_count for x in records) / n, 0),
        avg_active_calories=round(sum(x.active_calories for x in records) / n, 1),
        avg_spo2_avg=round(sum(x.spo2_avg for x in records) / n, 1),
    )


@mcp.tool()
def get_recent_user_context(limit: int = 5) -> RecentUserContextResponse:
    """
    Retrieves the most recent user lifestyle and stress check-in notes stored in
    user_context_memory (read-only).

    Args:
        limit: Maximum number of recent context entries to return (default: 5, max: 20)
    """
    limit = max(1, min(limit, 20))
    conn = get_ro_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, timestamp, date, event_type, trigger_reason,
                   user_response, context_summary
            FROM user_context_memory
            ORDER BY id DESC
            LIMIT ?;
        """, (limit,))
        rows = cursor.fetchall()
    finally:
        conn.close()

    entries = [
        UserContextEntry(
            id=int(r["id"]),
            timestamp=str(r["timestamp"]),
            date=str(r["date"]),
            event_type=str(r["event_type"]),
            trigger_reason=str(r["trigger_reason"]),
            user_response=str(r["user_response"]),
            context_summary=str(r["context_summary"]),
        )
        for r in rows
    ]
    return RecentUserContextResponse(entries_returned=len(entries), entries=entries)


@mcp.tool()
def get_workout_history(days: int = 14) -> WorkoutHistoryResponse:
    """
    Retrieves workout sessions in IST (exercise type, duration, calories, distance,
    mean/max HR, VO2 max, and post-exercise heart rate recovery drop).

    Args:
        days: Number of recent days relative to the latest recorded workout date (default: 14, max: 60)
    """
    days = max(1, min(days, 60))
    conn = get_ro_connection()
    try:
        cur = conn.cursor()
        max_date_row = cur.execute("SELECT MAX(date_ist) FROM workouts;").fetchone()
        max_date = max_date_row[0] if max_date_row and max_date_row[0] else None
        if not max_date:
            return WorkoutHistoryResponse(days_analyzed=days, total_workouts=0, total_workout_min=0.0, total_workout_kcal=0.0, sessions=[])
        cutoff = (datetime.strptime(max_date, "%Y-%m-%d") - timedelta(days=days - 1)).strftime("%Y-%m-%d")
        rows = cur.execute("""
            SELECT date_ist, start_time_ist, exercise_name, duration_min, calories,
                   distance_m, mean_hr, max_hr, vo2_max, recovery_hr_drop_1min
            FROM workouts
            WHERE date_ist >= ?
            ORDER BY start_time_ist DESC
            LIMIT 40;
        """, (cutoff,)).fetchall()
    finally:
        conn.close()

    sessions = [
        WorkoutItem(
            date_ist=r["date_ist"],
            start_time_ist=r["start_time_ist"],
            exercise_name=r["exercise_name"],
            duration_min=float(r["duration_min"]),
            calories=float(r["calories"]),
            distance_m=float(r["distance_m"]),
            mean_hr=float(r["mean_hr"] or 0.0),
            max_hr=float(r["max_hr"] or 0.0),
            vo2_max=float(r["vo2_max"] or 0.0),
            recovery_hr_drop_1min=float(r["recovery_hr_drop_1min"] or 0.0),
        )
        for r in rows
    ]
    vo2s = [s.vo2_max for s in sessions if s.vo2_max > 0]
    return WorkoutHistoryResponse(
        days_analyzed=days,
        total_workouts=len(sessions),
        total_workout_min=round(sum(s.duration_min for s in sessions), 1),
        total_workout_kcal=round(sum(s.calories for s in sessions), 1),
        latest_vo2_max=vo2s[0] if vo2s else None,
        sessions=sessions,
    )


@mcp.tool()
def get_stress_and_cardio_trends(days: int = 14) -> CardioStressTrendResponse:
    """
    Retrieves daily IST stress scores, alerted stress timestamps, daytime heart rate,
    raw HRV (RMSSD & SDNN), respiratory rate, ECG counts, breathing, mindfulness, and mood notes.

    Args:
        days: Number of recent days to return (default: 14, max: 30)
    """
    days = max(1, min(days, 30))
    conn = get_ro_connection()
    try:
        rows = list(reversed(conn.execute("""
            SELECT date_ist, stress_avg, stress_max, alerted_stress_count, alerted_stress_times_ist,
                   hr_avg_bpm, hr_min_bpm, hr_max_bpm, hrv_rmssd_raw_ms, hrv_sdnn_ms,
                   resp_rate_avg, ecg_count, breathing_cycles, mindfulness_min, mood_notes
            FROM daily_cardio_stress
            ORDER BY date_ist DESC
            LIMIT ?;
        """, (days,)).fetchall()))
    finally:
        conn.close()

    records = [
        DailyCardioStressRecord(
            date_ist=r["date_ist"],
            stress_avg=float(r["stress_avg"] or 0.0),
            stress_max=float(r["stress_max"] or 0.0),
            alerted_stress_count=int(r["alerted_stress_count"] or 0),
            alerted_stress_times_ist=json.loads(r["alerted_stress_times_ist"] or "[]"),
            hr_avg_bpm=float(r["hr_avg_bpm"] or 0.0),
            hr_min_bpm=float(r["hr_min_bpm"] or 0.0),
            hr_max_bpm=float(r["hr_max_bpm"] or 0.0),
            hrv_rmssd_raw_ms=float(r["hrv_rmssd_raw_ms"] or 0.0),
            hrv_sdnn_ms=float(r["hrv_sdnn_ms"] or 0.0),
            resp_rate_avg=float(r["resp_rate_avg"] or 0.0),
            ecg_count=int(r["ecg_count"] or 0),
            breathing_cycles=int(r["breathing_cycles"] or 0),
            mindfulness_min=float(r["mindfulness_min"] or 0.0),
            mood_notes=json.loads(r["mood_notes"] or "[]"),
        )
        for r in rows
    ]
    stress_vals = [x.stress_avg for x in records if x.stress_avg > 0]
    resp_vals = [x.resp_rate_avg for x in records if x.resp_rate_avg > 0]
    return CardioStressTrendResponse(
        days_analyzed=len(records),
        avg_stress=round(sum(stress_vals) / len(stress_vals), 1) if stress_vals else 0.0,
        total_alerted_stress=sum(x.alerted_stress_count for x in records),
        avg_resp_rate=round(sum(resp_vals) / len(resp_vals), 1) if resp_vals else 0.0,
        records=records,
    )


@mcp.tool()
def get_granular_sleep_and_goals(days: int = 7) -> SleepGoalsAndNapsResponse:
    """
    Retrieves granular IST sleep timing (bedtime, waketime, actual vs awake minutes,
    stage breakdown, sleep latency, efficiency, naps) and official Samsung Health user goals.

    Args:
        days: Number of recent nights to summarize (default: 7, max: 30)
    """
    days = max(1, min(days, 30))
    conn = get_ro_connection()
    try:
        sleep_rows = list(reversed(conn.execute("""
            SELECT date_ist, bedtime_ist, waketime_ist, total_sleep_min, actual_sleep_min,
                   awake_min, light_min, deep_min, rem_min, sleep_score, efficiency,
                   sleep_latency_min, mental_recovery, physical_recovery,
                   nap_count, nap_total_min, nap_energy_delta
            FROM sleep_details_and_naps
            ORDER BY date_ist DESC
            LIMIT ?;
        """, (days,)).fetchall()))
        goal_rows = conn.execute(
            "SELECT goal_type, target_value, updated_at_ist FROM user_health_goals;"
        ).fetchall()
    finally:
        conn.close()

    sleep_records = [
        GranularSleepRecord(
            date_ist=r["date_ist"], bedtime_ist=r["bedtime_ist"] or "", waketime_ist=r["waketime_ist"] or "",
            total_sleep_min=float(r["total_sleep_min"] or 0.0), actual_sleep_min=float(r["actual_sleep_min"] or 0.0),
            awake_min=float(r["awake_min"] or 0.0), light_min=float(r["light_min"] or 0.0),
            deep_min=float(r["deep_min"] or 0.0), rem_min=float(r["rem_min"] or 0.0),
            sleep_score=float(r["sleep_score"] or 0.0), efficiency=float(r["efficiency"] or 0.0),
            sleep_latency_min=float(r["sleep_latency_min"] or 0.0),
            mental_recovery=float(r["mental_recovery"] or 0.0), physical_recovery=float(r["physical_recovery"] or 0.0),
            nap_count=int(r["nap_count"] or 0), nap_total_min=float(r["nap_total_min"] or 0.0),
            nap_energy_delta=float(r["nap_energy_delta"] or 0.0),
        )
        for r in sleep_rows
    ]
    user_goals = [
        HealthGoalItem(goal_type=g["goal_type"], target_value=g["target_value"], updated_at_ist=g["updated_at_ist"] or "")
        for g in goal_rows
    ]
    return SleepGoalsAndNapsResponse(days_analyzed=len(sleep_records), sleep_records=sleep_records, user_goals=user_goals)


def run_standalone_test():
    """Smoke test to verify all 8 read-only MCP tools."""
    print("--- [SMOKE TEST] FastMCP Biometric Telemetry Tools (8 Tools) ---")
    sleep = get_sleep_summary(days=7)
    print(f"1. get_sleep_summary(7): {sleep.days_analyzed}d | avg={sleep.avg_sleep_hours}h | deep={sleep.avg_deep_sleep_min}m")
    hrv = get_hrv_trend(days=14)
    print(f"2. get_hrv_trend(14): {hrv.days_analyzed}d | HRV={hrv.baseline_hrv_rmssd}ms | RHR={hrv.baseline_resting_hr}bpm")
    anom = detect_biometric_anomalies(z_threshold=1.5, lookback_days=30)
    print(f"3. detect_biometric_anomalies(30d): {anom.total_anomalies} events across {len(anom.anomalous_dates)} dates")
    snap = get_daily_readiness_snapshot(days=7)
    print(f"4. get_daily_readiness_snapshot(7): energy={snap.avg_energy_score} | steps={snap.avg_step_count} | kcal={snap.avg_active_calories}")
    ctx = get_recent_user_context(limit=5)
    print(f"5. get_recent_user_context(5): {ctx.entries_returned} entries")
    wk = get_workout_history(days=14)
    print(f"6. get_workout_history(14): {wk.total_workouts} workouts | {wk.total_workout_min}m | {wk.total_workout_kcal}kcal | VO2={wk.latest_vo2_max}")
    cs = get_stress_and_cardio_trends(days=14)
    print(f"7. get_stress_and_cardio_trends(14): {cs.days_analyzed}d | avg_stress={cs.avg_stress} | alerted={cs.total_alerted_stress} | resp={cs.avg_resp_rate}")
    sg = get_granular_sleep_and_goals(days=7)
    print(f"8. get_granular_sleep_and_goals(7): {sg.days_analyzed}d | goals={[(g.goal_type, g.target_value) for g in sg.user_goals]}")
    print("\n[SUCCESS] All 8 FastMCP tools verified with read-only SQLite URI.")


if __name__ == "__main__":
    if "--test" in sys.argv:
        run_standalone_test()
    else:
        # Start the FastMCP server over standard stdio transport
        try:
            mcp.run()
        except AttributeError:
            run_standalone_test()
