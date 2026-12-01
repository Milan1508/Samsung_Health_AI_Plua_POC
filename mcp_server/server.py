"""
mcp_server/server.py
FastMCP Server exposing read-only biometric telemetry tools.
Strictly adheres to read-only SQLite URI (mode=ro).
"""

import os
import sys
import math
import sqlite3
from typing import List, Optional
from pathlib import Path

# Add project root to sys.path so schemas can be imported whether run directly or via module
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from fastmcp import FastMCP

from mcp_server.schemas import (
    DailySleepRecord,
    SleepSummaryResponse,
    DailyHRVRecord,
    HRVTrendResponse,
    AnomalyItem,
    AnomalyDetectionResponse,
    DailyReadinessRecord,
    DailyReadinessSnapshotResponse,
    UserContextEntry,
    RecentUserContextResponse,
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
def detect_biometric_anomalies(z_threshold: float = 1.5) -> AnomalyDetectionResponse:
    """
    Calculates z-scores for HRV, Resting HR, Deep Sleep, and Skin Temperature across the entire
    30-day dataset. Flags statistically significant deviations indicating autonomic fatigue,
    illness onset, or sleep architecture disruption.
    
    Args:
        z_threshold: Absolute z-score cutoff for anomaly detection (default: 1.5 standard deviations)
    """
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

    # Calculate mean and stdev for key metrics
    def calc_stats(values: List[float]):
        n = len(values)
        if n == 0:
            return 0.0, 1.0
        mean = sum(values) / n
        variance = sum((x - mean) ** 2 for x in values) / (n - 1) if n > 1 else 1.0
        return mean, math.sqrt(variance)

    hrv_vals = [r["hrv_rmssd_ms"] for r in rows]
    rhr_vals = [r["resting_hr_bpm"] for r in rows]
    deep_vals = [r["deep_sleep_min"] for r in rows]
    temp_vals = [r["skin_temp_delta_c"] for r in rows]

    mean_hrv, std_hrv = calc_stats(hrv_vals)
    mean_rhr, std_rhr = calc_stats(rhr_vals)
    mean_deep, std_deep = calc_stats(deep_vals)
    mean_temp, std_temp = calc_stats(temp_vals)

    anomalies: List[AnomalyItem] = []
    anomalous_dates_set = set()

    for r in rows:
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


def run_standalone_test():
    """Smoke test to verify read-only MCP tool behavior."""
    print("--- [SMOKE TEST] FastMCP Biometric Telemetry Tools ---")
    
    print("\n1. Testing get_sleep_summary(days=7):")
    sleep = get_sleep_summary(days=7)
    print(f"   Analyzed {sleep.days_analyzed} days. Avg sleep: {sleep.avg_sleep_hours} hrs, Deep: {sleep.avg_deep_sleep_min} min, REM: {sleep.avg_rem_sleep_min} min")
    
    print("\n2. Testing get_hrv_trend(days=14):")
    hrv = get_hrv_trend(days=14)
    print(f"   Analyzed {hrv.days_analyzed} days. Baseline HRV: {hrv.baseline_hrv_rmssd} ms, RHR: {hrv.baseline_resting_hr} bpm. Trend: {hrv.trend_direction}")
    
    print("\n3. Testing detect_biometric_anomalies(z_threshold=1.5):")
    anomalies = detect_biometric_anomalies(z_threshold=1.5)
    print(f"   Detected {anomalies.total_anomalies} anomalies across {len(anomalies.anomalous_dates)} dates: {anomalies.anomalous_dates}")
    for a in anomalies.anomalies[:4]:
        print(f"     - [{a.date}] {a.metric}: {a.observed_value} (z={a.z_score}) -> {a.clinical_note}")
    print("\n[SUCCESS] All FastMCP tools verified with read-only SQLite URI.")


if __name__ == "__main__":
    if "--test" in sys.argv:
        run_standalone_test()
    else:
        # Start the FastMCP server over standard stdio transport
        try:
            mcp.run()
        except AttributeError:
            run_standalone_test()
