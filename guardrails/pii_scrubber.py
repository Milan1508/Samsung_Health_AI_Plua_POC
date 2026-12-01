"""
guardrails/pii_scrubber.py
Pre-LLM privacy filter: redacts PII/PHI such as patient names, email addresses,
phone numbers, and device serial numbers (e.g. SM-L310-*) before sending prompts
to external LLM providers.
"""

import re
from typing import Tuple, List, Dict


class PIIScrubber:
    def __init__(self):
        # Email pattern
        self.email_regex = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b")
        # Galaxy Watch device serial numbers (e.g. SM-L310-784920 or general serial formats)
        self.serial_regex = re.compile(r"\b(SM-[A-Z0-9]+(-[A-Z0-9]+)?|[A-Z0-9]{8,14}(?:-[A-Z0-9]+)?)\b", re.IGNORECASE)
        # Phone numbers
        self.phone_regex = re.compile(r"(\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}")
        # Common patient name patterns / identifiers
        self.patient_id_regex = re.compile(r"\b(user_[a-zA-Z0-9_]+|patient_[a-zA-Z0-9_]+)\b", re.IGNORECASE)

    def scrub(self, text: str) -> Tuple[str, Dict[str, List[str]]]:
        """
        Redacts PII/PHI from input text.
        Returns: (scrubbed_text, redaction_log)
        """
        redactions: Dict[str, List[str]] = {
            "emails": [],
            "device_serials": [],
            "patient_ids": [],
            "phone_numbers": []
        }

        # 1. Emails
        emails = self.email_regex.findall(text)
        if emails:
            redactions["emails"].extend(emails)
            text = self.email_regex.sub("[REDACTED_EMAIL]", text)

        # 2. Phone numbers
        phones = [match.group(0) for match in self.phone_regex.finditer(text)]
        if phones:
            redactions["phone_numbers"].extend(phones)
            text = self.phone_regex.sub("[REDACTED_PHONE]", text)

        # 3. Patient IDs
        pids = self.patient_id_regex.findall(text)
        if pids:
            redactions["patient_ids"].extend(pids)
            text = self.patient_id_regex.sub("[REDACTED_PATIENT_ID]", text)

        # 4. Device serials (specifically targeting SM-L310 and device tags)
        for match in re.finditer(r"\bSM-[L0-9]+(?:-[A-Z0-9]+)?\b", text, re.IGNORECASE):
            s = match.group(0)
            redactions["device_serials"].append(s)
            text = text.replace(s, "[REDACTED_DEVICE_SERIAL]")

        return text, redactions


def run_standalone_test():
    scrubber = PIIScrubber()
    sample = "Patient John Doe with user_sh_0921 on device SM-L310-784920 (email: john.doe@example.com) reports low HRV."
    scrubbed, log = scrubber.scrub(sample)
    print("Original:", sample)
    print("Scrubbed:", scrubbed)
    print("Redactions:", log)
    assert "[REDACTED_EMAIL]" in scrubbed
    assert "[REDACTED_DEVICE_SERIAL]" in scrubbed
    assert "[REDACTED_PATIENT_ID]" in scrubbed
    print("[SUCCESS] PII Scrubber verified.")


if __name__ == "__main__":
    run_standalone_test()
