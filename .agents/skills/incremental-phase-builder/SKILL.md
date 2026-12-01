---
name: incremental-phase-builder
description: Enforces strict single-phase, diff-first incremental development with human approval gates, small readable code edits, and zero hardcoded stubs or mock LLM fallbacks. Use whenever implementing features, refactoring code, or executing any phase from LLM_UPGRADE_README.md in this repository.
---

# Incremental Phase Builder (Diff-First & Zero-Mock Discipline)

## Goal
Ensure the human developer can read, understand, and verify every single line of code changed. Prevent sweeping multi-file rewrites, silent hardcoding shortcuts, and mock/template fallbacks.

---

## Mandatory 4-Stage Execution Protocol

You MUST follow these four stages in exact order for every coding request. **Never skip a gate.**

### Stage 1: Scope Lock & Pre-Edit Blueprint (HARD STOP)
Before creating or modifying **any** file:
1. State the exact **single Phase** (or sub-task) you are executing. If the user asks to "do everything" or "run all phases," refuse politely and ask to start with the next single incomplete phase.
2. List the **exact files** you will touch (strictly limited to that phase's allowed files—never exceed 3 files in one pass unless adding markdown knowledge docs).
3. Inspect the current implementation of those target files first so your plan reflects real symbols and line structures.
4. Output a short **Edit Blueprint** (max 8 bullets):
   * Functions/classes to add or modify (with brief purpose).
   * Specific hardcoded/mock/template lines you will delete.
   * The exact CLI command or check you will run to verify the change live.
5. **STOP and ask:** *"Do you approve this blueprint? Reply 'go' to apply these edits."* Do not edit files until the user confirms.

### Stage 2: Surgical, Readable Implementation
Once approved:
1. Modify **only** the approved files and approved scope.
2. Write clean, explicit Python/JS that the developer can explain live in a technical interview:
   * Keep helper functions concise (target under 40 lines per function).
   * Use explicit Pydantic models for structured LLM outputs and tool schemas.
   * Avoid unnecessary abstractions, clever metaprogramming, or mega-refactors of untouched code.
3. Preserve existing working code outside the phase scope.

### Stage 3: Live Verification (Real Data, Real APIs)
1. Run the verification command from Stage 1 against the real local SQLite database (`data/telemetry.db`) and live OpenAI API.
2. Report the **actual observed output** (including real latency in ms, real token counts, actual MCP tool calls, or actual retrieval scores).
3. If a command fails due to a missing dependency, key, or schema mismatch, diagnose and fix the real root cause—never hide it behind a mock.

### Stage 4: Human Diff Walkthrough & Commit Checkpoint (HARD STOP)
1. Summarize every edited file with a plain-English bulleted walkthrough of what changed and **why** (specifically highlighting key architecture lines the user should review in `git diff`).
2. Provide a ready-to-run `git diff --stat` and suggested `git commit -m "..."` message.
3. **STOP completely.** Do NOT begin the next phase until the user explicitly confirms they have reviewed the diff and instructs you to proceed.

---

## Strict Anti-Blunder & Zero-Hardcoding Rules

You are **strictly forbidden** from doing any of the following:
* **NO Fake LLM Responses:** Never write keyword `if/else` routing or canned string templates where an LLM call is specified.
* **NO Silent Mock Fallbacks:** Never write `except Exception: return "<default response>"` to mask API, SQLite, or FAISS failures. Always log and surface explicit errors.
* **NO Hardcoded Metrics or UI Copy:** Never hardcode latencies (e.g., `"2.1 ms"`), biometric values (e.g., `"52 bpm"`, `"172.5ms"`), dataset sizes (e.g., `"629 days"`), or static daily schedules.
* **NO Deterministic Math via LLM:** Never prompt an LLM to calculate averages, z-scores, or readiness scores—compute them in Python and pass the results to the LLM.
* **NO Scope Creep:** Do not touch files outside the current phase's allowed file list, and do not implement out-of-scope features (cron schedulers, OAuth, auth flows, full UI rewrites).

---

## Pre-Delivery Self-Audit Checklist
Before presenting Stage 4 to the user, verify internally:
- [ ] Did I touch ONLY the files approved in Stage 1?
- [ ] Are there zero canned/template responses or fake metrics left in the modified files?
- [ ] Are all new LLM outputs or MCP tool payloads typed with Pydantic?
- [ ] Can every new function be read and explained in under 60 seconds?
- [ ] Did live verification actually execute against real SQLite data and OpenAI?

---

## Example Behavior

**Good Stage 1 Response:**
> **Scope Lock:** Phase 1 — Real Multi-Model Routing & Expanded MCP Tools
> **Target Files:** `server.py`, `schemas.py`, `graph.py`
> **Blueprint:**
> - `schemas.py`: Add `ReadinessSnapshot` and `UserContextEntry` Pydantic models.
> - `server.py`: Add read-only tools `get_daily_readiness_snapshot(days)` and `get_recent_user_context(limit)` using existing `mode=ro` SQLite helper.
> - `graph.py`: Delete keyword `if "hrv" in query` branch and hardcoded 7-day sleep/reasoning templates. Add `gpt-4o-mini` Pydantic `RouteDecision` router, live `gpt-4o-mini` fast lookup node, and live `gpt-4o` deep reasoning node with IST time + real token/latency capture.
> **Verification:** Run a 2-query Python check against `graph.py` verifying real routing, live MCP calls, and OpenAI token metadata.
>
> Do you approve this blueprint? Reply **go** to apply these edits.

**Bad Behavior (NEVER DO THIS):**
> Immediately editing 7 files across Phases 1–4 without asking, adding a `try/except` that falls back to a static recovery plan, and claiming "Everything is upgraded!"