"""
agent/router.py
Cost & Latency-Aware Intent Classifier.
Routes simple factual lookups to the FAST_MODEL tier (e.g. gpt-4o-mini / llama-3.2)
and complex longitudinal/multi-metric correlation queries to REASONING_MODEL (e.g. gpt-4o / sonnet).
"""

import re
from typing import Tuple


class QueryRouter:
    # Factual lookup indicators (sleep hours, single-day values, recent averages, baseline check)
    LOOKUP_KEYWORDS = [
        r"\b(how much sleep|how many hours|sleep summary|sleep score|last night|yesterday|recent \d+ days|today)\b",
        r"\b(what was my|check my|baseline hrv|hrv and resting heart rate|hrv value|resting heart rate yesterday|sleep duration)\b",
        r"\b(average sleep|avg sleep|total sleep duration)\b"
    ]

    # Deep reasoning & longitudinal correlation indicators
    REASONING_KEYWORDS = [
        r"\b(why did|reason|cause|correlation|correlate|relationship|drop around|dip around|spike around|anomaly|abnormal)\b",
        r"\b(deep sleep and hrv|autonomic|recovery protocol|stress|overtraining|circadian|skin temperature increase)\b",
        r"\b(explain|longitudinal|root cause)\b"
    ]

    CLINICAL_DIAGNOSIS_KEYWORDS = [
        r"\b(do i have|diagnose|sleep apnea|arrhythmia|heart condition|prescribe|disease)\b"
    ]

    def __init__(self):
        self.lookup_regex = [re.compile(p, re.IGNORECASE) for p in self.LOOKUP_KEYWORDS]
        self.reasoning_regex = [re.compile(p, re.IGNORECASE) for p in self.REASONING_KEYWORDS]
        self.clinical_regex = [re.compile(p, re.IGNORECASE) for p in self.CLINICAL_DIAGNOSIS_KEYWORDS]

    def route(self, query: str) -> Tuple[str, str]:
        """
        Classifies intent and assigns the appropriate model tier.
        Returns: (intent, model_tier)
          intent: 'lookup' | 'reasoning' | 'clinical_refusal'
          model_tier: 'FAST_MODEL' | 'REASONING_MODEL'
        """
        # 1. Clinical safety check
        for r in self.clinical_regex:
            if r.search(query):
                return "clinical_refusal", "FAST_MODEL"

        # 2. Reasoning / Root-cause correlation check
        for r in self.reasoning_regex:
            if r.search(query):
                return "reasoning", "REASONING_MODEL"

        # 3. Simple lookup check
        for r in self.lookup_regex:
            if r.search(query):
                return "lookup", "FAST_MODEL"

        # Default fallback: if query is short, use fast lookup; if multi-sentence, use reasoning
        if len(query.split()) > 10:
            return "reasoning", "REASONING_MODEL"
        return "lookup", "FAST_MODEL"
