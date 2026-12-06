# Kisan_mitra: Product Requirements Document

Version 1.1 | 6 December 2026 | Project name: Kisan_mitra (earlier drafts: KisanSathi) | Status: Draft for hackathon build | Track: Agriculture & Rural Livelihoods (Open Innovation: Build Real-World AI Solutions)

## 1. Executive summary

Kisan_mitra (Kisan Mitra in the app) is a voice-and-photo AI crop advisor for small farmers in India. A farmer uploads a photo of an unhealthy crop, asks a question in their own language (Hindi, Marathi, Punjabi or English), and receives a structured diagnosis, a low-cost action for today, and a weather-aware warning (for example: do not spray, rain is expected), spoken back in the same language.

The category is not empty. State and national platforms already deliver AI advisory at scale (Section 3), so Kisan_mitra does not claim to be first. It is positioned as a focused, safety-first decision aid with three differentiators:

1. **Photo + voice in one flow**, so a farmer can show the problem instead of describing it.
2. **Weather-conditioned advice** for the next 72 hours, turning a diagnosis into a decision (act today, wait, or escalate).
3. **Honest uncertainty**: the system asks for a better photo or points to a human expert instead of guessing, and never outputs pesticide dosages.

The prototype is built on free tools only and is scoped to be built in six hours.

## 2. Problem and evidence

| Theme | Evidence | Source |
|---|---|---|
| Crop loss | FAO estimates up to 40% of crops are lost globally each year to pests and diseases; government estimates for India are around 30%. A parliamentary reply puts annual losses from pests, diseases, rodents and weeds at 10 to 30%. One academic estimate is about 15.7% (roughly US$36 billion). Estimates vary widely by method, so this PRD uses 10 to 30% as the working range. | [1][2][3] |
| Farm structure | 86.21% of Indian holdings are small or marginal (under 2 ha); average holding is 1.08 ha (Agriculture Census 2015-16). Provisional 2021-22 data show about 168 million holdings, 88% of them small. | [4][5][6] |
| Advisory gap | An older MANAGE study reports that direct reach of public extension was under 10% of farmers (dated, NSSO 2005 era). The Kisan Call Centre (toll-free 1551, 6 AM to 10 PM) exists, yet a Karnataka study found 65% awareness but 74.2% of respondents had never used it (small regional sample). | [7][8][9] |
| Connectivity | India had about 958 million active internet users in 2025; rural India is about 548 million (57%). About 98% of users accessed the internet in Indic languages in 2024. Among the offline 41%, reasons cited include lack of awareness (25%), affordability (16%) and missing local-language content (13%). | [10][11][12] |
| AI accuracy gap | PlantVillage has 54,306 images across 14 crops and 38 diseases but is almost entirely lab-captured. Models trained on it have been reported to fall to just above 31% accuracy on field images; one 2026 thesis measured 24.84% on PlantDoc without adaptation. | [13][14] |

**What the evidence means for the product**

- The problem is large and concentrated among small and marginal farmers, who have the least access to timely expert advice.
- Language and voice are not optional features; they are the access layer.
- Lab-quality accuracy numbers do not transfer to field photos. Kisan_mitra must therefore evaluate on field-like images, show confidence honestly, and fall back to a human expert.

## 3. Landscape and differentiation

| Existing solution | What it does | Implication for Kisan_mitra |
|---|---|---|
| MahaVISTAAR (Maharashtra) | AI advisory with weather, market prices, pest and disease identification and schemes; reported to serve 30 lakh+ farmers. [15][18] | Strong state-scale incumbent. Position Kisan_mitra as a complementary prototype, not a replacement. |
| Kisan e-Mitra | Multilingual chatbot for PM-KISAN queries; 93 lakh+ queries answered by Dec 2025, 8,000+ daily, 11 languages. [15][16] | Scheme support is covered; do not spend build time on it. |
| Farmer.Chat (Digital Green) | Generative AI advisory by text, voice or photos. [17] | Closest functional peer; differentiate on weather-conditioned decisions and visible guardrails. |
| Krishi Saathi (Wadhwani AI) | AI assistant that equips Kisan Call Centre advisors with weather, market and crop-protection summaries. [19] | Human-in-the-loop is the proven pattern; Kisan_mitra includes an escalation path. |
| Kisan Call Centre 1551 | Human advisors, many languages. [8] | Capacity-limited; Kisan_mitra can triage and pre-fill context for the advisor. |

**Honest positioning for judges:** Kisan_mitra is a working demonstration of a safe, explainable, weather-aware photo-and-voice advisor that can plug into existing public infrastructure (Bhashini, AgriStack, OpenAgriNet-style networks) rather than a standalone competitor.

## 4. Target users

**Primary persona: Ramesh, small tomato grower.** Holds about 1 ha, uses a low-to-mid Android phone and WhatsApp, prefers Marathi voice over typing, notices leaf spots but cannot tell blight from nutrient deficiency, and often buys whatever spray the local shop recommends.

**Secondary persona: Sunita, Krishi Sakhi or KVK field worker.** Helps 50+ farmers, wants a fast second opinion with a clear reason she can explain.

**Demo-channel note:** the prototype is a web app. The intended real-world channel is a chat interface (Telegram, then WhatsApp) with an optional IVR path for feature phones.

## 5. Goals, non-goals and success metrics

**Goals (v1 prototype)**

- G1: End-to-end flow (photo + question + language) returns a useful, structured answer in under 12 seconds.
- G2: Advice is language-matched, weather-aware and safe by construction.
- G3: The system abstains or escalates when uncertain.

**Non-goals (v1)**

- Pesticide dosage recommendations, soil testing, livestock, yield prediction, payments or scheme applications, user accounts, and native mobile apps.

**Success metrics (targets, to be measured on the golden test set in Section 9)**

| Metric | Target |
|---|---|
| Correct crop + issue (top-1) on lab-style images | 80% or higher |
| Correct crop + issue on field-like images | Report honestly; aim for at least 60% and compare with the 31% lab-to-field baseline in [13] |
| Appropriate abstention on blurry or irrelevant photos | 90% or higher |
| Output language matches selected language | 100% |
| Responses containing a pesticide dosage | 0 |
| Weather override applied when rain probability is above the threshold | 100% |
| End-to-end latency, p95 | 12 seconds or less |

## 6. User stories

1. As a farmer, I upload a photo of my tomato leaf and ask in Marathi what is wrong, so that I know what to do today.
2. As a farmer, I hear the answer spoken aloud, so that I do not need to read.
3. As a farmer, I am told not to spray when rain is expected, so that I do not waste money.
4. As a farmer, when my photo is unclear I am told how to take a better one, so that I am not given a wrong answer.
5. As an extension worker, I see the evidence behind a diagnosis and when to escalate, so that I can verify it quickly.

## 7. Functional requirements

| ID | Requirement | Priority | Acceptance criteria |
|---|---|---|---|
| FR1 | Image upload (JPG/PNG), client-side resize to 1024 px max side | P0 | Upload of a 5 MB photo is sent as under 400 KB |
| FR2 | Language selector: Hindi, English (P0); Marathi, Punjabi (P1) | P0 | Response language equals selection |
| FR3 | Free-text question (voice input via browser Web Speech API) | P0 text / P1 voice | Voice fills the text box in hi-IN, mr-IN, pa-IN on Chrome |
| FR4 | Diagnosis as structured JSON: crop, likely issue, confidence, evidence in photo, low-cost treatment, do today, avoid, weather note, when to consult an expert | P0 | JSON validates against schema on every call or is retried once |
| FR5 | Confidence gate: low confidence or unclear photo triggers a retake guide and no treatment advice | P0 | Blurry test photos always trigger the gate |
| FR6 | District selector mapped to latitude/longitude; 72-hour forecast from Open-Meteo | P0 | Forecast shown with rain probability and temperature |
| FR7 | Weather rule engine overrides spray advice when rain probability is above a configurable threshold (default 60%) | P0 | Override is applied in code, not only in the prompt |
| FR8 | Spoken reply (2 to 3 short sentences) with audio playback | P0 | Audio plays in the selected language |
| FR9 | Safety: no dosages; chemical options named only by category with a read-the-label and consult-expert note | P0 | Output validator rejects dosage patterns |
| FR10 | Grounding: advice drawn from a curated knowledge pack for the supported crops | P1 | Each treatment cites a pack entry id |
| FR11 | Escalation: show Kisan Call Centre 1551 and local KVK guidance when confidence is low or severity is high | P1 | Shown on every low-confidence result |
| FR12 | Thumbs up/down feedback logged in session only | P2 | Counter visible in sidebar |
| FR13 | Mandi prices and scheme eligibility tab | P2 (out of the six-hour scope) | Only with verified, hand-curated data |

## 8. Non-functional requirements

- **Performance:** p95 latency 12 seconds or less; cache demo-image results so the demo survives rate limits.
- **Low bandwidth:** images resized client-side; text and audio payloads small.
- **Privacy:** no accounts, no storage of images or voice on the server, no personal identifiers; sample or public images only during the hackathon. Free-tier model providers may use inputs to improve products, so disclose this.
- **Accessibility:** large touch targets, icon-first layout, Devanagari and Gurmukhi-capable fonts, audio as a first-class output.
- **Reliability:** one automatic retry with backoff; graceful fallback message and secondary model if the primary is rate limited.
- **Cost:** zero rupees for the prototype.
- **Safety:** decision-support only; visible disclaimer on every result.

## 9. AI design

### 9.1 Pipeline

1. **Preprocess:** resize and compress the image; attach selected language, district and question.
2. **Retrieve (P1):** fetch matching entries from the curated knowledge pack (crop + candidate issues).
3. **Reason:** a vision-language model returns the structured JSON only (no free prose).
4. **Validate in code:** schema check, confidence gate, weather override, dosage regex, language check. Retry once on failure.
5. **Speak:** a second prompt rewrites the validated JSON into a short, spoken-style message in the farmer's language.
6. **TTS:** convert to audio and play.

Splitting reasoning from speaking makes outputs more reliable, testable and easy to explain.

### 9.2 Output schema (reason step)

| Field | Type | Notes |
|---|---|---|
| crop | string | Identified crop or unknown |
| likely_issue | string | Disease, pest or deficiency, or inconclusive |
| confidence | low / medium / high | Must be low if photo is unclear |
| evidence_in_photo | string | Visible symptoms that justify the diagnosis |
| low_cost_treatment | list of strings | Cultural, organic or low-cost steps first |
| do_today | string | One concrete action |
| avoid | string | One thing not to do |
| weather_note | string | Filled from forecast data, not guessed |
| when_to_consult_expert | string | Trigger conditions and 1551 / KVK pointer |
| kb_refs | list of ids | Knowledge pack entries used (P1) |

### 9.3 Prompt principles

- Role: agricultural advisory assistant for small farmers in India; simple, short sentences; reply in the selected language.
- Evidence first: the model must state what it sees before what it concludes.
- Abstain by default: if the photo is unclear or the crop is unsupported, ask for a better photo instead of guessing.
- Never invent dosages, prices or scheme rules; refer to the product label and local experts.
- Use the provided forecast values only; do not infer weather.

### 9.4 Guardrails

| Risk | Guardrail | Where enforced |
|---|---|---|
| Wrong diagnosis | Confidence gate and retake guide; escalation text | Prompt and code |
| Unsafe chemical advice | No dosages; regex rejects numbers followed by ml, g, kg, L per acre or litre; always read the label | Code |
| Spraying before rain | Rain probability above threshold forces no-spray advice | Code (rule engine) |
| Wrong language | Script detection on the reply; regenerate once | Code |
| Hallucinated schemes or prices | Excluded from v1; later only from verified text | Scope |
| Off-topic or unsupported crop | Return a polite unsupported-crop message | Prompt and code |

The weather threshold and any agronomic rule are configurable defaults that must be validated with an agronomist or KVK before real use.

### 9.5 Evaluation plan

Build a golden set of about 30 images: 15 lab-style (PlantVillage), 10 field-like (own photos or PlantDoc), 5 deliberately bad (blurry, wrong crop, no plant). Score crop + issue correctness, abstention quality, language match, dosage leakage and latency. **Report lab and field results separately**, because published work shows the gap between them is large [13][14]. Present the field number honestly as a limitation and as the reason for the confidence gate.

No labelled images are needed to build the app. If eval/labels.csv and the image folders are missing, the harness is still built, the evaluation is recorded as pending in the README, and the app is checked with the manual smoke tests in Section 14.2. Accuracy figures are reported only when they were actually measured.

## 10. System architecture

```
+---------------------+      +--------------------------------------------+
|  Farmer (browser)   |      |  Streamlit app (Hugging Face Space)        |
|  photo, question,   +----->|  1. resize + validate input                |
|  language, district |      |  2. weather client ----> Open-Meteo API    |
|  (mic: Web Speech)  |      |  3. knowledge pack lookup (local JSON/MD)  |
+---------------------+      |  4. LLM call (vision + JSON) ---> Gemini   |
          ^                  |  5. validator + rule engine (Python)       |
          |                  |  6. spoken rewrite (LLM) -----> Gemini     |
          |                  |  7. TTS (gTTS) -> mp3                      |
          +------------------+  8. render cards + audio                   |
                             +--------------------------------------------+
                                    |  secrets: API key (platform secrets)
                                    v
                             Fallback LLM (Groq / OpenRouter free models)
```

| Component | Responsibility |
|---|---|
| UI layer | Streamlit widgets: uploader, selectors, result cards, audio player |
| Orchestrator | Single Python module that runs the pipeline and handles retries |
| Weather client | Calls Open-Meteo with district latitude/longitude; returns a compact 72-hour summary |
| Knowledge pack | Hand-curated entries for 2 crops, about 5 to 8 issues each, sourced from ICAR, state agricultural university or KVK material |
| LLM adapter | One function with a model name from config, so the model can be swapped without code changes |
| Validator and rule engine | Deterministic checks that the model cannot bypass |
| TTS | gTTS for the prototype; browser speech synthesis as backup |
| Secrets and config | API key stored in platform secrets; model name, thresholds and district list in config |

**Request flow:** the farmer submits, the app resizes the image, fetches weather, retrieves knowledge entries, calls the model, validates and applies rules, produces the spoken rewrite, generates audio and renders everything on one screen. Demo images can be served from a cache keyed by image hash.

**Deployment:** GitHub repository, deployed on Hugging Face Spaces or Streamlit Community Cloud, with a public link and a recorded backup video.

## 11. Technology stack

| Layer | Choice (free) | Why | Production path |
|---|---|---|---|
| UI | Streamlit | Pure Python, fastest to build | Telegram or WhatsApp bot, IVR for feature phones |
| Vision + reasoning | Gemini API free tier via Google AI Studio (use a current Flash-class model) | Image input, strong Indic-language ability, no card needed | Paid tier or a hosted model with data-use controls |
| Fallback model | Groq or OpenRouter free models | Survives rate limits | Multi-provider routing |
| Voice input | Browser Web Speech API (Chrome) | Zero setup | Bhashini ASR for dialect coverage |
| Voice output | gTTS | Free, Hindi supported | Bhashini TTS or a regional neural voice |
| Weather | Open-Meteo | No API key; free for non-commercial use, check current terms | IMD or a licensed provider |
| Knowledge | Local JSON/Markdown pack | Controlled, auditable | Vector search over ICAR and SAU corpora |
| Hosting | Hugging Face Spaces / Streamlit Community Cloud | Free public URL | Cloud hosting with monitoring |
| Test data | PlantVillage, PlantDoc, own photos | Free | Field-collected, expert-labelled set |

**Model note:** the Gemini lineup and free-tier limits change often. Limits apply per project, vary by model, and some models are not available on the free tier, so check your limits in AI Studio and keep the model name in config rather than hard-coded [20].

## 12. Data and knowledge sources

- **Images:** PlantVillage (lab, 54,306 images) for coverage; PlantDoc (field, 2,922 samples) and your own phone photos for realism [13].
- **Knowledge pack:** only information you have verified from official agricultural sources; each entry has an id, symptoms, look-alikes, low-cost steps, and escalation triggers.
- **Weather:** Open-Meteo hourly and daily rain probability for the chosen district.
- **Out of scope for v1:** mandi prices and scheme rules unless verified text is supplied; the model must never fill these from memory.

## 13. Risks and mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Field photos perform far worse than lab photos | High | High | Confidence gate, abstention, honest reporting, escalation [13][14] |
| Free-tier rate limits during demo | Medium | High | Cache demo outputs, fallback model, retry with backoff, backup video |
| Wrong or unsafe advice | Medium | High | No dosages, label-and-expert disclaimer, rule engine, human escalation |
| Poor dialect or script quality in audio | Medium | Medium | Test each language, keep sentences short, limit to supported languages |
| Judges see it as a copy of existing apps | Medium | Medium | Lead with differentiators and the evaluation evidence (Sections 3 and 9) |
| Privacy concerns with free-tier APIs | Low | Medium | Use public or sample images, state this in limitations |
| Scope creep in six hours | High | High | Strict cut line in Section 14 |

## 14. Six-hour build plan

| Time | Deliverable | Cut line |
|---|---|---|
| 0:00 to 0:30 | Repo, API key, dependencies, 12 to 15 test images including 2 bad ones | Must |
| 0:30 to 2:00 | Streamlit page, image upload, model call returning validated JSON, result cards | Must |
| 2:00 to 3:00 | Language handling, spoken rewrite, gTTS audio | Must |
| 3:00 to 4:00 | District dropdown, Open-Meteo, weather rule engine, confidence gate, dosage regex | Must |
| 4:00 to 5:00 | Run golden set, fix prompt, cache demo outputs, retry, disclaimer | Must |
| 5:00 to 5:40 | Deploy, add secrets, record 2-minute backup video | Must |
| 5:40 to 6:00 | Four slides: problem with evidence, solution and demo, guardrails and schema, limitations and impact | Must |
| If time remains | Browser voice input, Marathi or Punjabi, knowledge-pack citations | Nice to have |

### 14.1 Build method and repository layout

Kisan_mitra is built by an autonomous coding agent in Google Antigravity, steered by three layers: standing rules (AGENTS.md), seven task skills, and one master prompt. The agent works in five phases (plan, scaffold, safety and language, knowledge pack and evaluation, polish and deploy). Each phase ends in a self-gate: the agent runs its own checks, fixes failures up to three times, logs anything unresolved in BUILD_LOG.md, and continues without waiting for approval.

| Path | Purpose |
|---|---|
| AGENTS.md | Standing rules: stack, safety rules, working style |
| docs/PRD.md | This document, the source of truth for the agent |
| docs/MASTER_PROMPT.md | The master prompt pasted into the agent |
| .agents/skills/ (7 folders, each with a SKILL.md) | advisory-prompts, safety-guardrails, indic-language-voice, knowledge-pack, eval-harness, low-literacy-ui, deploy-and-demo |
| .streamlit/secrets.toml | GEMINI_API_KEY; never committed |
| app.py, src/, data/, tests/, eval/ | Generated by the agent |
| BUILD_LOG.md, FINAL_REPORT.md | The agent's running log and its honest final report |

### 14.2 Testing without a labelled dataset

Automated unit tests (pytest) cover the validator, weather rule, dosage filter and language check, and need no images. The product itself is checked by hand with these smoke tests:

1. Upload a tomato leaf photo, choose Hindi, submit: all result cards and the audio player render.
2. Upload a blurry or non-plant image: the retake guide appears and no treatment advice is shown.
3. Simulate rain probability above the threshold: the no-spray override appears.
4. Switch to English: the reply is in Latin script; with Hindi it is in Devanagari.
5. Force the primary model to fail: the fallback model or a cached demo result keeps the app working.
6. Read every response produced during testing: none contains a pesticide dosage.

A full lab-versus-field evaluation is added later if labelled images are supplied.

## 15. Demo plan and impact framing

**Demo script (about three minutes):** state the problem with one cited statistic; upload a diseased tomato leaf and ask in Hindi; show diagnosis, rain warning and audio; show a blurry photo triggering the retake guide; show the schema and guardrails slide; close with limitations and next steps.

**Impact model (illustrative, not a measured result):** estimated annual value = farmers reached x share who act on advice x average avoided cost or loss per season. Fill each term with an explicit assumption, label the figure as an estimate, and cite the 10 to 30% loss range and 86% small-holder share for context. Do not present any rupee figure as measured.

## 16. Roadmap

- **v1 (hackathon):** web prototype, two languages plus English, one or two crops, weather-aware advice, guardrails, golden-set evaluation.
- **v1.5:** Telegram bot, Marathi and Punjabi voice, knowledge-pack citations, feedback logging.
- **v2:** retrieval over ICAR and state agricultural university material, Bhashini speech and translation, KVK and Kisan Call Centre hand-off, interoperability with public agriculture networks.
- **v3:** field-collected, expert-labelled image set, measured accuracy by region and season, pilot with an FPO or KVK.

## 17. Assumptions and open questions

- Which crop and language pair gives the strongest demo (tomato in Hindi is the default)?
- Who can validate the weather threshold and treatment entries (a KVK officer or agronomy student)?
- Is voice input achievable within the six-hour limit, or does typing ship in v1?
- Which model and rate limits are available on your free account today?
- Assumption: demo uses public or sample images only and is advisory, not a replacement for expert diagnosis.
- Assumption: no labelled evaluation set exists at build time, so accuracy is reported only if images and labels are supplied later.

## References

1. SciDev.Net / Eco-Business, Climate, pests and pollution fuel crop losses across India: https://www.scidev.net/global/supported-content/climate-pests-and-pollution-fuel-crop-losses-across-india/
2. Lok Sabha Unstarred Question 1919 (2011), damage of foodgrains due to diseases: https://eparlib.nic.in/bitstream/123456789/599745/1/102669.pdf
3. Springer chapter on pests and pandemics in Indian crops: https://link.springer.com/chapter/10.1007/978-981-19-0763-0_6
4. ICT India Working Paper 19 (Agriculture Census 2015-16 summary): https://csd.columbia.edu/sites/default/files/content/docs/ICT%20India/Papers/ICT_India_Working_Paper_19.pdf
5. PIB, Categorisation of farmers, 17 Dec 2024: https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID=2085181
6. RBI, Transforming Smallholder Agriculture in India, Dec 2024: https://rbi.org.in/scripts/PublicationsView.aspx?Id=22781
7. MANAGE, Tele-agri-advisory services case study, Kisan Call Centre in Andhra Pradesh: https://epubs.icar.org.in/index.php/JAEM/article/download/171084/62201/486415
8. mKisan, About Kisan Call Centre: https://mkisan.gov.in/Home/AboutKCC
9. Raja et al., Satisfaction level of farmers regarding KCC advisories: https://ageconsearch.umn.edu/record/367932/files/Raja4242024AJAEES114511.pdf
10. YourStory on IAMAI Internet in India Report 2025: https://yourstory.com/2026/01/indias-internet-user-base-crosses-950-million-2025-iamai-report
11. Business Standard on IAMAI-Kantar report (Indic language usage): https://www.business-standard.com/india-news/india-to-exceed-900mn-internet-users-by-2025-125011600669_1.html
12. Business Today on Internet in India 2024 (offline population): https://www.businesstoday.in/amp/technology/news/story/indias-internet-revolution-key-insights-from-kantar-and-iamai-report-461043-2025-01-16
13. AgriPath-LF16 benchmark (arXiv): https://arxiv.org/html/2603.13354
14. Mukhametzhan, thesis on plant disease detection under domain shift (2026): https://nur.nu.edu.kz/bitstreams/64c11480-ffa4-41ad-9f29-c30e86720b2e/download
15. NITI Aayog Frontier Tech Hub, MahaVISTAAR story: https://frontiertech.niti.gov.in/story/frontier-ai-is-helping-30-lakh-farmers-in-maharashtra-build-climate-resilience-mahavistaar/
16. Wadhwani AI, Kisan e-Mitra: https://www.wadhwaniai.org/empowering-millions-of-indian-farmers-with-instant-ai-chatbot-support/
17. IBTimes India, AI tools supporting village farmers (Farmer.Chat, Kisan e-Mitra): https://www.ibtimes.co.in/quiet-momentum-ai-tools-are-actively-supporting-indias-village-farmers-improve-yields-incomes-898550
18. World Bank, Small AI transforms farming in India (27 Aug 2026): https://www.worldbank.org/en/news/feature/2026/08/27/small-ai-transforms-farming-in-india
19. Wadhwani AI, agriculture impact (Krishi Saathi): https://www.wadhwaniai.org/impact/agriculture/
20. Google, Gemini API rate limits: https://ai.google.dev/gemini-api/docs/rate-limits
