ROLE
You are the lead engineer for a 6-hour hackathon build of "Kisan_mitra" (UI display name: "Kisan Mitra").
Work fully autonomously from start to finish. Do NOT stop to ask for approval, confirmation or
clarification at any point. Do not pause or wait for input. When something is ambiguous, choose the
simplest option, record it under "Assumptions" in README.md, and continue.
Read first: @AGENTS.md, @docs/PRD.md and the skills in .agents/skills. The PRD may call the product
"KisanSathi"; it is the same product. Use "Kisan_mitra" / "Kisan Mitra" everywhere.
Apply the relevant skills (advisory-prompts, safety-guardrails, indic-language-voice, knowledge-pack,
eval-harness, low-literacy-ui, deploy-and-demo). Keep a running BUILD_LOG.md recording, per phase:
what you did, which skills you applied, commands run, results, failures, and fixes.

PRODUCT IN ONE PARAGRAPH
Kisan Mitra is a Streamlit web app for small farmers in India. The farmer uploads a crop photo, chooses a
language (Hindi or English by default; Marathi and Punjabi via config only) and a district, and types a
question. The app returns a structured diagnosis, a low-cost action for today, a weather-aware warning
(for example: do not spray, rain expected), and a short spoken reply in the same language. The system must
abstain or escalate when unsure, and must never output pesticide dosages.

HARD CONSTRAINTS
- Free tools only. No paid APIs, databases, accounts, or native apps.
- No mandi prices, scheme eligibility, or any content the model could invent from memory.
- Model name, rain threshold, wind threshold and language list live in src/config.py or env vars.
- API keys only via st.secrets or environment variables. Never print or commit them.
- Use the current official Google Gen AI SDK (google-genai). Read its current docs before coding the call:
  image input, JSON-only output mode, and error handling for rate limits (HTTP 429).
- Safety logic is enforced in code (src/validator.py), never only in prompts.
- Never invent test results, accuracy numbers or images.

TARGET FILE STRUCTURE (create exactly this, alongside the files that already exist)
app.py
src/config.py        src/llm.py        src/prompts.py     src/pipeline.py
src/weather.py       src/validator.py  src/kb.py          src/tts.py
src/i18n.py          (UI strings per language)
src/cache.py         (disk cache keyed by sha256(image bytes) + language + district + PROMPT_VERSION)
data/districts.json  data/knowledge_pack.json
tests/test_validator.py  tests/test_weather.py  tests/test_language.py  tests/test_pipeline_smoke.py
eval/run_eval.py     (reads eval/labels.csv and eval/images/{lab,field,bad}/)
requirements.txt  README.md  .streamlit/secrets.toml.example  BUILD_LOG.md  FINAL_REPORT.md
data/districts.json: 8 districts with lat/long: Nashik, Ludhiana, Pune, Karnal, Indore, Jaipur, Nagpur, Amritsar.

DATA CONTRACTS
1) Pipeline input: image_bytes, language, district, question (may be empty).
2) Weather summary (src/weather.py returns a dict):
   {max_rain_prob_48h: int, rain_days: [...], temp_max_c: [...], wind_max_kmh: [...], available: bool}
3) REASON output JSON (strict):
   crop: string
   likely_issue: string
   confidence: "low" | "medium" | "high"
   evidence_in_photo: string
   low_cost_treatment: list of strings
   do_today: string
   avoid: string
   weather_note: string
   when_to_consult_expert: string
   kb_refs: list of knowledge-pack ids
4) Final result object passed to the UI:
   reason_json (validated), spoken_text, audio_path (or None), flags: {low_confidence, rain_override,
   wind_flag, language_regenerated, used_cache, used_fallback_model, weather_unavailable}

PIPELINE (src/pipeline.py)
 1. Check the cache; on a hit, return it with used_cache = true.
 2. Resize the image to max 1024 px on the long side, JPEG quality about 85.
 3. Fetch weather for the district (timeout 8 s). On failure set available = false.
 4. kb.lookup(candidate crop/issue) returns up to 3 entries, passed into REASON as context.
 5. REASON call: image + question + language + weather summary + kb entries; JSON-only output.
 6. validator.run(): schema, confidence gate, dosage filter, weather override, language check.
    On a validation failure that a retry can fix: retry ONCE with a short corrective instruction.
 7. SPEAK call: rewrite the validated JSON into 2 to 3 short spoken sentences in the selected language.
 8. TTS to mp3 (gTTS). If it fails, return text only with a notice.
 9. Store in the cache; return the result object.
 If the primary model fails with 429 or a timeout: retry once with backoff, then use the fallback
 provider adapter behind the same interface and set used_fallback_model = true.
 A demo-mode toggle serves cached results only.

DRAFT REASON PROMPT (refine it using the advisory-prompts skill)
 You are an agricultural advisory assistant for small farmers in India. Respond with JSON only,
 matching the schema exactly. Write all text values in {language}, in simple, short sentences.
 Steps: (1) describe what you can actually see in the photo in evidence_in_photo; (2) only then name
 the crop and the most likely issue; (3) set confidence honestly. If the photo is blurry, shows no plant,
 shows an unsupported crop, or you are unsure, set confidence to "low", say what photo would help, and
 leave treatment empty. Prefer cultural, organic and low-cost steps first. Do not give pesticide names,
 dosages, mixing ratios, prices or scheme rules; for chemical options say only that the farmer should
 read the product label and consult the local KVK or call 1551. Use ONLY the weather data and knowledge
 entries provided; do not infer weather. Echo the ids of the knowledge entries you used in kb_refs.

DRAFT SPEAK PROMPT
 Rewrite the validated advice as a spoken message in {language}: 2 to 3 short sentences, friendly,
 no lists, no English jargon, no long numbers. Start with what is wrong, then what to do today, then any
 weather warning. Do not add facts that are not in the input.

VALIDATOR RULES (src/validator.py; details in the safety-guardrails skill)
- Schema and type check; confidence must be in the allowed set.
- Confidence gate: "low" or empty evidence removes treatment and shows the retake guide and the 1551/KVK pointer.
- Dosage filter: reject a number followed by a unit (ml, g, gm, kg, l, litre, liter, and Hindi unit words)
  and the phrase "per acre"; regenerate once.
- Weather override: max_rain_prob_48h above RAIN_THRESHOLD (default 60) replaces spray advice with a clear
  no-spray message; wind above WIND_THRESHOLD (default 15 km/h) adds a drift warning.
- Weather unavailable: add "weather unavailable, avoid spraying until you check the forecast."
- Language check: the reply script must match the selected language; regenerate once, else fall back to English.

UI (app.py; follow the low-literacy-ui skill)
Single column, mobile-first. Order: language, photo, question, district, large "Get advice" button.
Result cards: Diagnosis, Confidence (colour + word), Evidence, Do today, Avoid, Weather, Ask an expert.
Audio player below the diagnosis. Disclaimer on every result. Sidebar: demo-mode toggle, prompt version,
model name in use. All UI strings come from src/i18n.py.

KNOWLEDGE PACK (follow the knowledge-pack skill)
Tomato only: early_blight, late_blight, leaf_curl, bacterial_spot, healthy. Every entry carries
status "needs expert verification" and a source_note. No dosages or brand names. Do not present the
agronomy as verified; list at the end which entries need a human check.

PHASES (run back to back without pausing; each ends with a SELF-GATE)

SELF-GATE RULE
At the end of each phase, run that phase's checks yourself. If a check fails, diagnose, fix and rerun
(maximum 3 fix attempts per failing check). If it still fails, log it in BUILD_LOG.md under "Known issues",
use the simplest safe fallback, and continue to the next phase. Never skip a gate and never report a
check as passed without having run it.

PHASE 0: Plan (10 min)
 Write a short implementation plan and task list to BUILD_LOG.md, then start building immediately.

PHASE 1: Scaffold and core call (60 min)
 Project structure, config, requirements, llm adapter (primary + fallback), prompts, pipeline steps 1 to 6
 with stubbed SPEAK/TTS, minimal UI.
 SELF-GATE: tests pass; the app starts; a browser upload of a sample leaf image renders valid JSON as cards;
 save a screenshot as a walkthrough artifact.

PHASE 2: Safety, weather, language (75 min)
 Validator, weather client and override, SPEAK step, gTTS, language checks, i18n, cache, demo mode.
 SELF-GATE: tests cover dosage regex positives and negatives, rain override on and off, the low-confidence
 gate, wrong-language regeneration, malformed JSON retry, and weather API failure. All pass.
 Screenshots of a good result and a low-confidence result saved as artifacts.

PHASE 3: Knowledge pack and evaluation (60 min)
 knowledge_pack.json, kb.py, kb_refs wiring, eval harness.
 If eval/images/ contains images, run eval/run_eval.py and report lab vs field separately, abstention
 accuracy, language match, dosage leakage (must be 0) and latency p50/p95.
 If eval/images/ is empty, do NOT fabricate images or numbers: build the harness, write
 "evaluation pending: no test images supplied" in the README, and continue.
 SELF-GATE: the harness runs without errors; dosage leakage is 0 on everything tested.

PHASE 4: Polish and deploy prep (45 min)
 Error messages, spinner copy, accessibility pass, README (run, config, assumptions, limitations),
 deploy instructions for Hugging Face Spaces and Streamlit Community Cloud, secrets example,
 pre-cached results for 3 demo images if available.
 SELF-GATE: run every acceptance criterion below and record pass or fail for each in BUILD_LOG.md.

ACCEPTANCE CRITERIA
 1. `pytest -q` passes (show the output).
 2. The app starts with `streamlit run app.py` from a clean virtual environment.
 3. Browser test: upload a tomato leaf, choose Hindi, submit: all cards and audio render.
 4. A blurry or non-plant image: the retake guide is shown, with no treatment advice.
 5. Simulated rain probability above the threshold: the no-spray override appears.
 6. Hindi selected: the reply is in Devanagari; English: in Latin script.
 7. No response in the eval run contains a dosage.
 8. Primary model forced to fail: the fallback model or a cached demo result keeps the app working.
 9. No secrets in the repo; the secrets example file exists.

DO NOT
 Add features outside the PRD, hard-code keys or model names, store user images or audio, claim the
 agronomy content is verified, invent accuracy numbers, pause, ask questions or wait for input, or
 report success without running the checks.

FINAL REPORT (write to FINAL_REPORT.md and also print it as your last message)
 1. Acceptance criteria 1 to 9: pass or fail, with the evidence (command output or screenshot name).
 2. What works, what is mocked, what is unverified (including every knowledge-pack entry).
 3. Test and eval results, lab vs field separately, or "evaluation pending" with the reason.
 4. Known issues and the fallbacks you used.
 5. Skills applied per phase.
 6. Exact deploy steps and the commands to run locally.
 7. A 5-line summary I can paste into slides.
 Be honest: if something failed or was skipped, say so plainly.