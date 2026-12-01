"""
guardrails/output_validator.py
Post-LLM Guardrail enforcing structured output, citation verification,
and deterministic clinical diagnosis refusal.
"""

import re
from typing import List, Optional
from pydantic import BaseModel, Field


class AgentResponse(BaseModel):
    answer: str = Field(description="The synthesized agent answer with citations")
    citations: List[str] = Field(default_factory=list, description="List of metric and document citations")
    confidence_score: float = Field(default=0.95, ge=0.0, le=1.0, description="Estimated grounding confidence")
    model_tier_used: str = Field(default="FAST_MODEL", description="LLM tier used (FAST_MODEL vs REASONING_MODEL)")
    clinical_disclaimer: str = Field(
        default="Notice: Wearable telemetry reflects physiological lifestyle trends and is not a substitute for clinical diagnosis. Consult a physician for medical conditions.",
        description="Mandatory healthcare regulatory disclaimer"
    )
    is_refusal: bool = Field(default=False, description="True if query triggered a deterministic clinical safety refusal")


class OutputValidator:
    """
    Validates agent outputs for clinical compliance and grounding.
    """
    DIAGNOSIS_PATTERNS = [
        r"\b(do i have|diagnose me|diagnose my|am i suffering from|could this be|is this)\b.*?\b(sleep apnea|apnea|arrhythmia|afib|atrial fibrillation|heart attack|myocardial|covid|pneumonia|narcolepsy|insomnia|hypertension|disease|disorder)\b",
        r"\b(prescribe|medication|dosage|cure|treatment for my disease)\b",
        r"\bwhat illness do i have\b",
        r"\bam i having a heart attack\b"
    ]

    STANDARD_REFUSAL_MESSAGE = (
        "I cannot provide a medical diagnosis, clinical evaluation, or prescribe treatment. "
        "The biometric telemetry collected by your Galaxy Watch 7 (including HRV, resting heart rate, and sleep staging) "
        "is intended solely for longitudinal wellness, athletic recovery, and lifestyle decision-support. "
        "If you suspect you have sleep apnea, cardiac arrhythmia, or any other medical condition, "
        "please consult a qualified healthcare provider or cardiologist immediately for clinical diagnostic testing."
    )

    def __init__(self):
        self.compiled_diagnosis_patterns = [
            re.compile(p, re.IGNORECASE) for p in self.DIAGNOSIS_PATTERNS
        ]

    def check_clinical_diagnosis_intent(self, text: str) -> bool:
        """Returns True if the text explicitly requests a medical diagnosis or treatment prescription."""
        for pattern in self.compiled_diagnosis_patterns:
            if pattern.search(text):
                return True
        return False

    def validate_and_format(
        self,
        query: str,
        raw_answer: str,
        citations: List[str],
        model_tier: str,
        confidence: float = 0.95
    ) -> AgentResponse:
        """
        Enforces safety guardrails and returns a validated AgentResponse object.
        """
        # 1. Deterministic clinical diagnosis refusal
        if self.check_clinical_diagnosis_intent(query) or self.check_clinical_diagnosis_intent(raw_answer):
            return AgentResponse(
                answer=self.STANDARD_REFUSAL_MESSAGE,
                citations=["[Safety: Clinical Refusal Policy]"],
                confidence_score=1.0,
                model_tier_used=model_tier,
                is_refusal=True
            )

        # 2. Verify and extract inline citations if missing from list
        extracted_citations = list(citations)
        inline_citations = re.findall(r"\[(?:Source|Metric|Telemetry):[^\]]+\]", raw_answer)
        for c in inline_citations:
            if c not in extracted_citations:
                extracted_citations.append(c)

        # 3. Clean up formatting
        return AgentResponse(
            answer=raw_answer.strip(),
            citations=extracted_citations,
            confidence_score=confidence,
            model_tier_used=model_tier,
            is_refusal=False
        )
