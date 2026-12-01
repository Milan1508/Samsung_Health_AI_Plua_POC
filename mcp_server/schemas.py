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


class WorkoutItem(BaseModel):
    date_ist: str = Field(description="Workout date in IST (YYYY-MM-DD)")
    start_time_ist: str = Field(description="Start timestamp in IST")
    exercise_name: str = Field(description="SDK exercise category name")
    duration_min: float = Field(description="Workout duration in minutes")
    calories: float = Field(description="Calories burned (kcal)")
    distance_m: float = Field(description="Distance covered in meters")
    mean_hr: float = Field(description="Average heart rate (bpm)")
    max_hr: float = Field(description="Peak heart rate (bpm)")
    vo2_max: float = Field(description="Estimated VO2 Max (mL/kg/min, 0 if unavailable)")
    recovery_hr_drop_1min: float = Field(description="Post-workout heart rate recovery drop (bpm)")


class WorkoutHistoryResponse(BaseModel):
    days_analyzed: int
    total_workouts: int
    total_workout_min: float
    total_workout_kcal: float
    latest_vo2_max: Optional[float] = None
    sessions: List[WorkoutItem]


class DailyCardioStressRecord(BaseModel):
    date_ist: str
    stress_avg: float
    stress_max: float
    alerted_stress_count: int
    alerted_stress_times_ist: List[str]
    hr_avg_bpm: float
    hr_min_bpm: float
    hr_max_bpm: float
    hrv_rmssd_raw_ms: float
    hrv_sdnn_ms: float
    resp_rate_avg: float
    ecg_count: int
    breathing_cycles: int
    mindfulness_min: float
    mood_notes: List[str]


class CardioStressTrendResponse(BaseModel):
    days_analyzed: int
    avg_stress: float
    total_alerted_stress: int
    avg_resp_rate: float
    records: List[DailyCardioStressRecord]


class GranularSleepRecord(BaseModel):
    date_ist: str
    bedtime_ist: str
    waketime_ist: str
    total_sleep_min: float
    actual_sleep_min: float
    awake_min: float
    light_min: float
    deep_min: float
    rem_min: float
    sleep_score: float
    efficiency: float
    sleep_latency_min: float
    mental_recovery: float
    physical_recovery: float
    nap_count: int
    nap_total_min: float
    nap_energy_delta: float


class HealthGoalItem(BaseModel):
    goal_type: str
    target_value: str
    updated_at_ist: str


class SleepGoalsAndNapsResponse(BaseModel):
    days_analyzed: int
    sleep_records: List[GranularSleepRecord]
    user_goals: List[HealthGoalItem]
