# Kisan_mitra (Kisan Mitra)

Kisan Mitra is a voice-and-photo crop advisory web application for small farmers in India. A farmer uploads a crop leaf photo, selects a language (`Hindi` or `English` by default; `Marathi` and `Punjabi` via config) and a district, optionally types or speaks a question, and receives:

- Visual evidence observed in the photo before diagnosis
- A structured diagnosis with honest confidence (`low` / `medium` / `high`)
- Low-cost cultural/sanitation actions for today (or a photo retake guide + Kisan Call Centre `1551` / KVK escalation when unsure)
- Weather-conditioned spray warnings from Open-Meteo (48-hour rain and wind thresholds enforced in code)
- A short spoken summary (2–3 sentences) played back as MP3 audio (`gTTS`)

---

## Quickstart (Streamlit App)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .streamlit/secrets.toml.example .streamlit/secrets.toml
# Add your GEMINI_API_KEY in .streamlit/secrets.toml (or export GEMINI_API_KEY=...)

streamlit run app.py
```

## Quickstart (Web Preview Server on Port 3000)

```bash
npm install
npm run dev
```

## Running Tests

```bash
# Python unit & smoke tests
pytest -q

# TypeScript deterministic validator tests
npx --yes tsx --test src/lib/validator.test.ts

# Evaluation harness
python eval/run_eval.py
```

---

## Configuration (`src/config.py` / Environment Variables)

| Variable | Default | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | *(required for live calls)* | Google AI Studio API key (`st.secrets` or env var) |
| `GEMINI_MODEL` | `gemini-4-hydrogen` | Primary vision + JSON Gemini model |
| `FALLBACK_MODEL` | `gemini-3.1-flash-lite` | Secondary model on 429 / timeout |
| `FALLBACK_PROVIDER` | `gemini` | `gemini`, `groq`, or `openrouter` |
| `GROQ_API_KEY` / `OPENROUTER_API_KEY` | *(optional)* | Optional third-party fallback API key |
| `RAIN_THRESHOLD` | `60` | 48h max rain probability (%) above which spraying is blocked in code |
| `WIND_THRESHOLD` | `15` | Max wind speed (km/h) above which a spray drift warning is added |
| `KISAN_LANGUAGES` | `hi,en` | Comma-separated enabled codes (`hi,en,mr,pa`) |
| `ENABLE_EXTRA_LANGUAGES` | `0` | Set to `1` to enable Marathi (`mr`) and Punjabi (`pa`) alongside `hi` and `en` |
| `KISAN_PROMPT_VERSION` | `v1.0.0` | Prompt version included in disk cache keys |

---

## Evaluation Status

**evaluation pending: no test images supplied.**

No labelled PlantVillage, PlantDoc, or field test images were supplied in `eval/images/` (`eval/labels.csv` is absent). In accordance with project rules, no synthetic evaluation images or fabricated accuracy numbers are reported. The evaluation harness (`eval/run_eval.py`) is implemented and verified to exit cleanly until real labelled images are placed under `eval/images/{lab,field,bad}/` with `eval/labels.csv`.

*(Note: `demo_samples/` and `data/demo_cache/` hold 3 clearly labeled synthetic demo fixtures solely for Demo Mode and smoke testing, never for accuracy evaluation.)*

---

## Assumptions

1. **Both Streamlit and Port-3000 Web Runtime**: Because this workspace hosts a Node/Express/Vite preview on port 3000 while the target file structure specifies a Python/Streamlit application, both the exact Python/Streamlit codebase (`app.py`, `src/*.py`, `tests/*.py`, `eval/run_eval.py`) and a matching Express + React web interface (`server.ts`, `src/App.tsx`, `src/lib/*`) are provided and verified.
2. **Tomato-Only Scope**: The curated knowledge pack (`data/knowledge_pack.json`) covers Tomato only (`early_blight`, `late_blight`, `leaf_curl`, `bacterial_spot`, `healthy`). Other crops trigger a low-confidence / expert escalation response.
3. **Demo Mode**: When `GEMINI_API_KEY` is not supplied, Demo Mode serves pre-cached results from `data/demo_cache/` for the 3 sample fixtures in `demo_samples/`.

---

## Limitations & Safety Disclosures

- **Agronomic Content Unverified**: Every entry in `data/knowledge_pack.json` carries `status: "needs expert verification"` and must be reviewed by a local Krishi Vigyan Kendra (KVK) agronomist before field deployment.
- **Weather Thresholds**: `RAIN_THRESHOLD=60` and `WIND_THRESHOLD=15` are configurable defaults and must be validated locally.
- **No Dosages**: The deterministic validator blocks numeric dosage quantities and per-acre rates; farmers must always read product labels and consult KVK or Kisan Call Centre `1551`.
- **Free-Tier Privacy**: Do not upload personally identifiable farmer photos to free-tier LLM APIs; free-tier providers may retain inputs under their terms. No user images or audio are persisted by Kisan Mitra on disk.

---

## Deployment

### Streamlit Community Cloud
1. Push this repository (ensuring `.streamlit/secrets.toml` is gitignored and NOT committed).
2. In Streamlit Community Cloud, create a new app pointing to `app.py` with Python 3.11.
3. In **App Settings -> Secrets**, add:
   ```toml
   GEMINI_API_KEY = "your-google-ai-studio-key"
   ```
4. Deploy and test with Demo Mode toggled off (live) and on (cached).

### Hugging Face Spaces (Streamlit SDK)
1. Create a new Space choosing **Streamlit** as the SDK.
2. Push the repository files (`app.py`, `requirements.txt`, `src/`, `data/`, `.streamlit/secrets.toml.example`).
3. Under **Space Settings -> Variables and secrets**, add secret `GEMINI_API_KEY` (and optional `KISAN_LANGUAGES=hi,en,mr,pa`).
4. Wait for the Space container to build `requirements.txt` and open port 8501.
