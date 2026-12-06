# Kisan_mitra Build Log

Started: 2026-12-06

## Phase 0: Plan
- **Actions**: Inspected container runtime (Python 3.11 + Node/Vite on port 3000), installed `uv` for clean Python `.venv` management, created `data/districts.json` (8 districts), `data/knowledge_pack.json` (5 tomato entries marked `needs expert verification`), `requirements.txt`, `.streamlit/secrets.toml.example`, and updated `.gitignore`.
- **Skills applied**: `ultra-mode`, `knowledge-pack`, `advisory-prompts`.

## Phase 1: Scaffold and Core Call
- **Actions**: Created `src/config.py`, `src/prompts.py`, `src/llm.py` (using `google-genai` SDK + fallback provider adapter with 429/timeout retry), `src/pipeline.py`, and `app.py`.
- **Commands & Results**: Initial `pytest -q` hit `ModuleNotFoundError: No module named 'src'` because pytest rootpath lacked `.`. Added `pytest.ini` (`pythonpath = .`).

## Phase 2: Safety, Weather, Language
- **Actions**: Implemented `src/validator.py` (schema validation, confidence gate, English+Indic dosage regex, rain/wind weather overrides, weather-unavailable fallback, Devanagari/Gurmukhi/Latin script detection), `src/weather.py` (Open-Meteo 8s timeout), `src/tts.py` (ephemeral gTTS MP3), `src/i18n.py` (`hi`, `en`, `mr`, `pa`), `src/cache.py` (disk cache + `data/demo_cache/`), and tests (`tests/test_validator.py`, `tests/test_weather.py`, `tests/test_language.py`, `tests/test_pipeline_smoke.py`).
- **Fixes from Browser Self-Gate**:
  1. Streamlit mobile screenshot (`430px`) showed `किसान मित्र` heading slightly clipped at top and button not full width; increased `.block-container` `padding-top: 3.5rem` and passed `width="stretch"`.
  2. Low-confidence card showed English `"48h max rain chance: 15%."` when `weather_note` was empty; localized via `weather_default_msg` in `src/i18n.py`.
- **Commands & Results**: `.venv/bin/pytest -q` -> `19 passed in 3.17s`. Captured `.aistudio/artifacts/computer_use/streamlit-good-hi-v2.png` and `streamlit-low-conf-v3.png`.
- **Skills applied**: `safety-guardrails`, `indic-language-voice`, `low-literacy-ui`, `computer-use`.

## Phase 3: Knowledge Pack and Evaluation
- **Actions**: Implemented `src/kb.py` (`lookup` returning up to 3 entries, `get_entries_by_ids`), wired `kb_refs` validation in `src/pipeline.py`, built `eval/run_eval.py` and `eval/images/.gitkeep`.
- **Commands & Results**: `.venv/bin/python eval/run_eval.py` -> `evaluation pending: no test images supplied (eval/labels.csv missing)`. Zero fabricated images or accuracy metrics.
- **Skills applied**: `knowledge-pack`, `eval-harness`.

## Phase 4: Polish, Web Preview (Port 3000) & Deploy Prep
- **Actions**: Built Express + `@google/genai` + Vite/React web preview (`server.ts`, `src/lib/*`, `src/components/*`, `src/App.tsx`), `src/lib/validator.test.ts` (`node:test`), `README.md`, and `FINAL_REPORT.md`. Populated 9 pre-cached demo entries in `data/demo_cache/` for the 3 fixtures in `demo_samples/`.
- **Fixes from Round 1 Browser Critique**:
  1. Missing English cache entries for 2 demo samples caused a 404 in Demo Mode when switching to English; generated English cache entries for all 3 samples.
  2. Duplicate accessible button label for file upload in `AdviceForm.tsx`; fixed with `aria-hidden` on hidden `<input>` and `aria-labelledby` on the single button.
  3. Simulated rain override updated `rain_days[0].rain_prob` in `server.ts` so UI forecast readout matches 85%.
- **Skills applied**: `ultra-mode`, `frontend-design`, `gemini-api`, `securecoder-persona`, `deploy-and-demo`, `computer-use`.

## Acceptance Criteria Verification Log
1. `pytest -q` passes: **PASS** (19 passed).
2. `streamlit run app.py` starts from clean `.venv`: **PASS** (verified on port 8501 with HTTP 200 `/_stcore/health` and Playwright render).
3. Browser test (tomato leaf, Hindi, all cards + audio render): **PASS** (`streamlit-good-hi-v2.png`).
4. Blurry / non-plant image triggers retake guide with no treatment advice: **PASS** (`streamlit-low-conf-v3.png` + `test_low_confidence_gate_strips_treatment`).
5. Simulated rain probability > threshold shows no-spray override: **PASS** (`r2-mobile-rain-override.png` + `test_rain_override_on_and_off`).
6. Hindi -> Devanagari; English -> Latin script: **PASS** (`tests/test_language.py` + `src/lib/validator.test.ts`).
7. No response in eval / tests contains a dosage: **PASS** (dosage leakage = 0 across validator tests, smoke tests, and demo cache; full image eval pending test images).
8. Primary model forced to fail -> fallback model or cached demo result keeps app working: **PASS** (`test_primary_429_triggers_fallback_and_cache` + Demo Mode UI).
9. No secrets in repo; `.streamlit/secrets.toml.example` exists: **PASS** (verified `.streamlit/secrets.toml.example` and `.env.example` exist, no secrets committed).
