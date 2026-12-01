"""
mcp_server/schemas.py
Pydantic schemas for FastMCP biometric telemetry tools.
"""

from typing import List, Optional
from pydantic import BaseModel, Field


class DailySleepRecord(BaseModel):
    date: str = Field(description="Date of measurement (YYYY-MM-DD)")
    total_sleep_hours: float = Field(description="Total sleep duration in hours")
    deep_sleep_min: float = Field(description="Deep sleep (N3 slow-wave) duration in minutes")
    rem_sleep_min: float = Field(description="Rapid Eye Movement sleep duration in minutes")
    deep_sleep_pct: float = Field(description="Percentage of total sleep spent in deep sleep")
    rem_sleep_pct: float = Field(description="Percentage of total sleep spent in REM sleep")
    sleep_score: Optional[float] = Field(default=None, description="Official Samsung Health Sleep Score (0-100)")


class SleepSummaryResponse(BaseModel):
    days_analyzed: int = Field(description="Number of days summarized")
    records: List[DailySleepRecord] = Field(description="Chronological daily sleep records")
    avg_sleep_hours: float = Field(description="Mean total sleep duration in hours")
    avg_deep_sleep_min: float = Field(description="Mean deep sleep in minutes")
    avg_rem_sleep_min: float = Field(description="Mean REM sleep in minutes")
    avg_sleep_score: Optional[float] = Field(default=None, description="Mean official sleep score")
    sleep_debt_flag: bool = Field(description="True if average sleep is under 7.0 hours")


class DailyHRVRecord(BaseModel):
    date: str = Field(description="Date of measurement (YYYY-MM-DD)")
    hrv_rmssd_ms: float = Field(description="Heart Rate Variability Root Mean Square of Successive Differences (ms)")
    resting_hr_bpm: float = Field(description="Nocturnal resting heart rate (bpm)")


class HRVTrendResponse(BaseModel):
    days_analyzed: int = Field(description="Number of days in analysis window")
    records: List[DailyHRVRecord] = Field(description="Chronological daily HRV and RHR records")
    baseline_hrv_rmssd: float = Field(description="Mean HRV RMSSD over the period")
    baseline_resting_hr: float = Field(description="Mean resting heart rate over the period")
    trend_direction: str = Field(description="HRV trend interpretation: 'optimal', 'stable', or 'suppressed'")


class AnomalyItem(BaseModel):
    date: str = Field(description="Date of the anomalous reading")
    metric: str = Field(description="Biometric parameter name")
    observed_value: float = Field(description="Recorded value on that day")
    baseline_mean: float = Field(description="30-day rolling baseline mean")
    baseline_std: float = Field(description="30-day rolling baseline standard deviation")
    z_score: float = Field(description="Standardized z-score")
    direction: str = Field(description="'elevated' or 'depressed' relative to healthy baseline")
    clinical_note: str = Field(description="Brief physiological context of the deviation")


class AnomalyDetectionResponse(BaseModel):
    z_threshold: float = Field(description="Threshold used for z-score anomaly flagging")
    total_anomalies: int = Field(description="Total count of flagged biometric anomalies")
    anomalous_dates: List[str] = Field(description="Unique dates showing multi-metric or severe anomalies")
    anomalies: List[AnomalyItem] = Field(description="Detailed anomaly records")


class DailyReadinessRecord(BaseModel):
    date: str = Field(description="Date of measurement (YYYY-MM-DD)")
    energy_score: float = Field(description="Official Samsung Health Energy Score (0-100)")
    step_count: float = Field(description="Consolidated daily step count")
    active_calories: float = Field(description="Daily active caloric burn (kcal)")
    spo2_avg: float = Field(description="Average nocturnal blood oxygen saturation (%)")


class DailyReadinessSnapshotResponse(BaseModel):
    days_analyzed: int = Field(description="Number of days summarized")
    start_date: Optional[str] = Field(default=None, description="Earliest date in snapshot window")
    end_date: Optional[str] = Field(default=None, description="Latest date in snapshot window")
    records: List[DailyReadinessRecord] = Field(description="Chronological daily readiness & activity records")
    avg_energy_score: float = Field(description="Mean Galaxy AI Energy Score across the window")
    avg_step_count: float = Field(description="Mean daily step count across the window")
    avg_active_calories: float = Field(description="Mean daily active calories across the window")
    avg_spo2_avg: float = Field(description="Mean nocturnal SpO2 (%) across the window")


class UserContextEntry(BaseModel):
    id: int = Field(description="Unique memory record ID")
    timestamp: str = Field(description="ISO timestamp when context was stored")
    date: str = Field(description="Biometric date associated with this context (YYYY-MM-DD)")
    event_type: str = Field(description="Category of stored interaction")
    trigger_reason: str = Field(description="Biometric or sentinel trigger that prompted this note")
    user_response: str = Field(description="User's reported explanation or lifestyle note")
    context_summary: str = Field(description="Concise summary of the stored context")


class RecentUserContextResponse(BaseModel):
    entries_returned: int = Field(description="Number of recent memory entries returned")
    entries: List[UserContextEntry] = Field(description="Most recent user context memory entries")
