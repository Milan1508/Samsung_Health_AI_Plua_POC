# Knowledge Base & Wearable UX Upgrade Plan

Tracking document for incremental upgrades to **Samsung Health AI+** following `.agents/skills/incremental-phase-builder/SKILL.md`.

---

## Step Overview & Status

- [x] **Step 1 — Chat `Shift+Enter` Multiline Fix** (`templates/index.html`)
  - Replace single-line `<input type="text" id="chatInput">` with an auto-resizing `<textarea id="chatInput" rows="1">`.
  - Submit on `Enter` (`!e.shiftKey`), insert newline + auto-grow on `Shift+Enter`, reset height after sending.
  - Add `whitespace-pre-wrap` to user chat bubbles (`appendUserBubble`) so multi-line prompts display line breaks faithfully.
  - **Verification:** Live served `GET /` check + Node.js handler verification + Playwright/UI or live check.

- [x] **Step 2 — Human-Readable UI Metric Formatting** (`templates/index.html`)
  - Add shared formatters (`formatDuration(minutes)` -> `Xh Ym` / `Ym`, `formatStageText(mins, total)` -> `Xh Ym (XX%)`, `getStressTier(score)` -> Samsung Health tiers `Relaxed` / `Normal` / `Elevated` / `High`).
  - Update **Hero Energy Summary**: display sleep duration in `Xh Ym` + stress tier label.
  - Update **Daily Activity**: format **14-Day Workouts** total duration (`1026.4 min` -> `17h 06m`).
  - Update **Sleep Card**: format **Total Actual Sleep** (`6.92 hrs` -> `6h 55m` actual sleep), format **Deep / REM / Light / Awake** stages as `Xh Ym (XX%)`, format **Sleep Latency** nicely (`16m`), and clarify **Physical / Mental Recovery** rounding (`57 / 72`).
  - Update **Vitals & Stress Card**: add qualitative Samsung Health tier badge beside `Daytime Stress`, spell out `breaths/min` for Respiratory Rate, and anchor HRV/RHR cleanly.
  - Update **Recent Workouts**: format each session's `duration_min` with `formatDuration` (`95 min` -> `1h 35m`, `32.8 min` -> `33m`).
  - **Verification:** Verify live rendered values against `/api/v1/dashboard` (`2026-11-22` data) and Node.js unit test on all formatters.

- [x] **Step 3 — PDF Ingestion Support in Hybrid RAG** (`rag/hybrid_retriever.py`, `requirements.txt` if present)
  - Install `pypdf` in Python 3.12 environment.
  - Extend `_compute_kb_hash` and `_load_and_chunk_knowledge_base` to recursively scan both `*.md` and `*.pdf` under `data/knowledge_base/` (including subfolders like `data/knowledge_base/pdfs/`).
  - Extract PDF text page-by-page using `pypdf.PdfReader`, normalize whitespace, and split into overlapping semantic paragraph chunks (~1,200 chars with 200-char overlap) tagged with `[Source: <filename>]` + `Page X`.
  - Keep existing Markdown `##` section chunking intact so all curated guides remain backwards-compatible.
  - **Verification:** Run `python rag/hybrid_retriever.py` with a real PDF present and verify hash caching + FAISS/BM25/Cross-Encoder scores.

- [x] **Step 4 — Knowledge Base Expansion (`literature-search-arxiv` + Open-Access Evidence Guides)**
  - Respect arXiv API Terms of Use (https://info.arxiv.org/help/api/index.html) and `.licenses/literature_search_arxiv_LICENSE.txt`.
  - Download vetted open-access arXiv PDFs into `data/knowledge_base/pdfs/` using `literature-search-arxiv/scripts/download_paper.py`:
    1. `2404.03408v1` — *Comparative Efficacy of Commercial Wearables for Circadian Rhythm Home Monitoring from Activity, Heart Rate, and Core Body Temperature* (`https://arxiv.org/pdf/2404.03408v1`)
    2. `2410.16169v1` — *The Interplay Between Physical Activity, Protein Consumption, and Sleep Quality in Muscle Protein Synthesis* (`https://arxiv.org/pdf/2410.16169v1`)
    3. `2107.08644v1` — *Effect of Meditation on Heart Rate Variability* (`https://arxiv.org/pdf/2107.08644v1`)
    4. `1708.08006v1` — *Effects of mindfulness on perceived stress levels and heart rate variability* (`https://arxiv.org/pdf/1708.08006v1`)
    5. `2606.28261v1` — *Habitual lifestyle timing explains circadian timing, but daily lifestyle changes do not, in free-living humans across 2000 days* (`https://arxiv.org/pdf/2606.28261v1`)
  - Supplement behavioral/clinical depth (where arXiv preprints don't cover consumer books) with curated, evidence-based reference Markdown guides grounded in NIH / CDC / AASM standards (CBT-I stimulus control, morning light/circadian entrainment, resonant breathing & vagal down-regulation, sleep debt recovery).
  - Rebuild persisted `data/faiss_index/` and run end-to-end retrieval + live AI Coach query checks verifying PDF + Markdown chunks are cited accurately.
