import "dotenv/config";
import crypto from "node:crypto";
import { execFile } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import express from "express";
import { GoogleGenAI, Type } from "@google/genai";
import { createServer as createViteServer } from "vite";
import {
  ALL_LANGUAGES,
  FALLBACK_MODEL,
  PRIMARY_MODEL,
  PROMPT_VERSION,
  RAIN_THRESHOLD,
  WIND_THRESHOLD,
  type AdvisoryResult,
  type DistrictInfo,
  type KnowledgeEntry,
  type LanguageCode,
  type WeatherSummary,
} from "./src/lib/config";
import { t } from "./src/lib/i18n";
import { containsDosage, detectScriptMatch, runValidator } from "./src/lib/validator";

const PORT = Number(process.env.PORT || 3000);
const ROOT_DIR = process.cwd();
const DATA_DIR = path.join(ROOT_DIR, "data");
const DEMO_CACHE_DIR = path.join(DATA_DIR, "demo_cache");
const DEMO_SAMPLES_DIR = path.join(ROOT_DIR, "demo_samples");

const DEMO_SAMPLE_FILES: Record<string, { id: string; file: string; labelHi: string; labelEn: string }> = {
  sample_early_blight: {
    id: "sample_early_blight",
    file: "sample_early_blight.jpg",
    labelHi: "टमाटर — अगेती झुलसा",
    labelEn: "Tomato — Early Blight",
  },
  sample_late_blight_rain: {
    id: "sample_late_blight_rain",
    file: "sample_late_blight_rain.jpg",
    labelHi: "टमाटर — पछेती झुलसा + बारिश",
    labelEn: "Tomato — Late Blight + Rain",
  },
  sample_tomato_leaf_curl: {
    id: "sample_tomato_leaf_curl",
    file: "sample_tomato_leaf_curl.jpg",
    labelHi: "टमाटर — पर्ण कुंचन",
    labelEn: "Tomato — Leaf Curl",
  },
  sample_rice_blast: {
    id: "sample_rice_blast",
    file: "sample_rice_blast.jpg",
    labelHi: "धान — पत्ती का झोंका",
    labelEn: "Rice — Leaf Blast",
  },
  sample_wheat_rust: {
    id: "sample_wheat_rust",
    file: "sample_wheat_rust.jpg",
    labelHi: "गेहूं — पीला रतुआ + हवा",
    labelEn: "Wheat — Yellow Rust + Wind",
  },
  sample_blurry_unclear: {
    id: "sample_blurry_unclear",
    file: "sample_blurry_unclear.jpg",
    labelHi: "धुंधली फोटो (कम भरोसा)",
    labelEn: "Blurry Photo (Low Conf)",
  },
};

function getEnabledLanguages(): LanguageCode[] {
  const raw = process.env.KISAN_LANGUAGES || "";
  if (raw.trim()) {
    const parsed = raw
      .split(",")
      .map((s) => s.trim().toLowerCase())
      .filter((c): c is LanguageCode => c in ALL_LANGUAGES);
    if (parsed.length > 0) return parsed;
  }
  if (["1", "true", "yes"].includes((process.env.ENABLE_EXTRA_LANGUAGES || "").toLowerCase())) {
    return ["hi", "en", "mr", "pa"];
  }
  return ["hi", "en"];
}

function loadDistricts(): DistrictInfo[] {
  const raw = fs.readFileSync(path.join(DATA_DIR, "districts.json"), "utf-8");
  return JSON.parse(raw) as DistrictInfo[];
}

function loadKnowledgePack(): KnowledgeEntry[] {
  const raw = fs.readFileSync(path.join(DATA_DIR, "knowledge_pack.json"), "utf-8");
  return JSON.parse(raw) as KnowledgeEntry[];
}

function makeCacheKey(imageBytes: Buffer, language: string, district: string): string {
  const imgHash = crypto.createHash("sha256").update(imageBytes).digest("hex");
  const raw = `${imgHash}:${language.trim().toLowerCase()}:${district.trim().toLowerCase()}:${PROMPT_VERSION}`;
  return crypto.createHash("sha256").update(raw, "utf-8").digest("hex");
}

const memoryCache = new Map<string, AdvisoryResult>();
const audioMemoryCache = new Map<string, Buffer>();

function readDemoCache(key: string): AdvisoryResult | null {
  if (memoryCache.has(key)) {
    return memoryCache.get(key) ?? null;
  }
  const candidate = path.join(DEMO_CACHE_DIR, `${key}.json`);
  if (!fs.existsSync(candidate)) return null;
  try {
    const parsed = JSON.parse(fs.readFileSync(candidate, "utf-8")) as AdvisoryResult;
    return parsed;
  } catch {
    return null;
  }
}

async function fetchWeather(districtName: string): Promise<WeatherSummary> {
  const districts = loadDistricts();
  const match = districts.find(
    (d) => d.name.toLowerCase() === districtName.trim().toLowerCase() || d.id.toLowerCase() === districtName.trim().toLowerCase()
  );
  if (!match) {
    return { max_rain_prob_48h: 0, rain_days: [], temp_max_c: [], wind_max_kmh: [], available: false };
  }
  const url = new URL("https://api.open-meteo.com/v1/forecast");
  url.searchParams.set("latitude", String(match.latitude));
  url.searchParams.set("longitude", String(match.longitude));
  url.searchParams.set("hourly", "precipitation_probability");
  url.searchParams.set("daily", "precipitation_probability_max,temperature_2m_max,wind_speed_10m_max");
  url.searchParams.set("timezone", "Asia/Kolkata");
  url.searchParams.set("forecast_days", "3");

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 8000);
  try {
    const resp = await fetch(url, { signal: controller.signal });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const payload = (await resp.json()) as {
      hourly?: { precipitation_probability?: Array<number | null> };
      daily?: {
        time?: string[];
        precipitation_probability_max?: Array<number | null>;
        temperature_2m_max?: Array<number | null>;
        wind_speed_10m_max?: Array<number | null>;
      };
    };
    const hourlyProbs = (payload.hourly?.precipitation_probability ?? [])
      .slice(0, 48)
      .filter((v): v is number => typeof v === "number");
    const daily = payload.daily ?? {};
    const times = daily.time ?? [];
    const dailyRain = daily.precipitation_probability_max ?? [];
    const maxRain48 =
      hourlyProbs.length > 0
        ? Math.max(...hourlyProbs)
        : Math.max(0, ...dailyRain.slice(0, 2).filter((v): v is number => typeof v === "number"));

    return {
      max_rain_prob_48h: Math.round(maxRain48),
      rain_days: times.slice(0, 3).map((date, idx) => ({
        date,
        rain_prob: Math.round(dailyRain[idx] ?? 0),
      })),
      temp_max_c: (daily.temperature_2m_max ?? []).slice(0, 3).filter((v): v is number => typeof v === "number"),
      wind_max_kmh: (daily.wind_speed_10m_max ?? []).slice(0, 3).filter((v): v is number => typeof v === "number"),
      available: true,
    };
  } catch {
    return { max_rain_prob_48h: 0, rain_days: [], temp_max_c: [], wind_max_kmh: [], available: false };
  } finally {
    clearTimeout(timer);
  }
}

function lookupKb(query: string): KnowledgeEntry[] {
  const entries = loadKnowledgePack();
  const q = query.trim().toLowerCase();
  if (!q) return entries.slice(0, 3);
  const scored = entries
    .map((entry) => {
      const hay = `${entry.id} ${entry.issue} ${entry.symptoms.join(" ")}`.toLowerCase();
      let score = 0;
      for (const tok of q.split(/\s+/)) {
        if (tok.length > 1 && hay.includes(tok)) score += 1;
      }
      return { score, entry };
    })
    .sort((a, b) => b.score - a.score);
  const matched = scored.filter((s) => s.score > 0).map((s) => s.entry);
  return (matched.length > 0 ? matched : entries).slice(0, 3);
}

function getGeminiClient(): GoogleGenAI | null {
  const apiKey = (process.env.GEMINI_API_KEY || "").trim();
  if (!apiKey) return null;
  return new GoogleGenAI({
    apiKey,
    httpOptions: {
      headers: {
        "User-Agent": "aistudio-build",
      },
    },
  });
}

function buildReasonPrompt(
  lang: LanguageCode,
  question: string,
  weather: WeatherSummary,
  kbEntries: KnowledgeEntry[],
  correctiveNote = ""
): string {
  const meta = ALL_LANGUAGES[lang];
  const kbJson = JSON.stringify(kbEntries, null, 2);
  const weatherJson = JSON.stringify(weather);
  const qText = question.trim() || "None provided.";

  let prompt = `You are an agricultural advisory assistant for small farmers in India.
Respond with valid JSON ONLY matching the required schema.
Write ALL natural-language text values in ${meta.name} (${meta.script} script) using simple, short sentences.
Keep "confidence" strictly one of "low", "medium", or "high", and "kb_refs" as exact knowledge pack IDs.

Steps:
1. Describe ONLY what you visibly observe in the photo inside "evidence_in_photo".
2. Only then state "crop" (any plant or crop leaf visible) and "likely_issue".
3. Set "confidence" honestly. If blurry, dark, no plant leaf is visible, or symptoms are unclear, set "confidence" to "low", explain what photo would help in "do_today", and leave "low_cost_treatment" empty []. Do NOT reject a clear leaf just because it is not Tomato.
4. Prefer cultural, organic, and low-cost steps first.
5. NEVER give pesticide brand names, dosages, ml/g/kg/litre amounts, mixing ratios, prices, or scheme rules; for chemical options state only to read the product label and consult KVK or call 1551.
6. Use ONLY the weather JSON below for "weather_note". If the leaf is Tomato and matches a provided knowledge pack entry, echo its ID in "kb_refs"; for other crops, return "kb_refs": [].

Farmer question: ${qText}
Provided weather summary: ${weatherJson}
Provided knowledge pack entries: ${kbJson}`;

  if (correctiveNote) {
    prompt += `\n\nIMPORTANT CORRECTION:\n${correctiveNote}`;
  }
  return prompt;
}

const REASON_RESPONSE_SCHEMA = {
  type: Type.OBJECT,
  properties: {
    crop: { type: Type.STRING },
    likely_issue: { type: Type.STRING },
    confidence: { type: Type.STRING },
    evidence_in_photo: { type: Type.STRING },
    low_cost_treatment: { type: Type.ARRAY, items: { type: Type.STRING } },
    do_today: { type: Type.STRING },
    avoid: { type: Type.STRING },
    weather_note: { type: Type.STRING },
    when_to_consult_expert: { type: Type.STRING },
    kb_refs: { type: Type.ARRAY, items: { type: Type.STRING } },
  },
  required: [
    "crop",
    "likely_issue",
    "confidence",
    "evidence_in_photo",
    "low_cost_treatment",
    "do_today",
    "avoid",
    "weather_note",
    "when_to_consult_expert",
    "kb_refs",
  ],
};

async function callGeminiWithRetryAndFallback(
  ai: GoogleGenAI,
  prompt: string,
  imageBase64: string | null,
  mimeType: string,
  jsonMode: boolean
): Promise<{ text: string; modelUsed: string; usedFallback: boolean }> {
  const primaryModel = process.env.GEMINI_MODEL || PRIMARY_MODEL;
  const fallbackModel = process.env.FALLBACK_MODEL || FALLBACK_MODEL;

  const contents = imageBase64
    ? [{ inlineData: { mimeType, data: imageBase64 } }, { text: prompt }]
    : prompt;

  const config = jsonMode
    ? { responseMimeType: "application/json", responseSchema: REASON_RESPONSE_SCHEMA }
    : undefined;

  let lastErr: unknown;
  for (let attempt = 0; attempt < 2; attempt++) {
    try {
      const resp = await ai.models.generateContent({
        model: primaryModel,
        contents,
        config,
      });
      if (!resp.text) throw new Error("Empty model response");
      return { text: resp.text, modelUsed: primaryModel, usedFallback: false };
    } catch (err) {
      lastErr = err;
      const msg = String(err).toLowerCase();
      const retryable = msg.includes("429") || msg.includes("resource_exhausted") || msg.includes("timeout");
      if (attempt === 0 && retryable) {
        await new Promise((r) => setTimeout(r, 1200));
        continue;
      }
      break;
    }
  }

  try {
    const resp = await ai.models.generateContent({
      model: fallbackModel,
      contents,
      config,
    });
    if (!resp.text) throw new Error("Empty fallback response");
    return { text: resp.text, modelUsed: fallbackModel, usedFallback: true };
  } catch (fbErr) {
    throw new Error(`Primary model failed (${String(lastErr)}); fallback failed (${String(fbErr)})`);
  }
}

async function synthesizeGttsMp3(text: string, lang: LanguageCode): Promise<string | null> {
  const venvPy = path.join(ROOT_DIR, ".venv", "bin", "python");
  if (!fs.existsSync(venvPy) || !text.trim()) return null;

  const audioId = crypto.createHash("sha256").update(`${lang}:${text}`).digest("hex").slice(0, 20);
  if (audioMemoryCache.has(audioId)) {
    return `/api/audio/${audioId}`;
  }

  const ttsLang = ALL_LANGUAGES[lang]?.ttsLang ?? "en";
  const pyScript = [
    "import sys, io",
    "from gtts import gTTS",
    "data = sys.stdin.read()",
    "buf = io.BytesIO()",
    `gTTS(text=data, lang=${JSON.stringify(ttsLang)}, slow=False).write_to_fp(buf)`,
    "sys.stdout.buffer.write(buf.getvalue())",
  ].join("\n");

  return new Promise((resolve) => {
    const child = execFile(
      venvPy,
      ["-c", pyScript],
      { encoding: "buffer", timeout: 10000, maxBuffer: 5 * 1024 * 1024 },
      (err, stdout) => {
        if (err || !stdout || stdout.length === 0) {
          resolve(null);
          return;
        }
        audioMemoryCache.set(audioId, stdout);
        if (audioMemoryCache.size > 40) {
          const oldest = audioMemoryCache.keys().next().value;
          if (oldest) audioMemoryCache.delete(oldest);
        }
        resolve(`/api/audio/${audioId}`);
      }
    );
    child.stdin?.write(text, "utf-8");
    child.stdin?.end();
  });
}

async function main() {
  const app = express();
  app.use(express.json({ limit: "12mb" }));

  app.get("/api/bootstrap", (_req, res) => {
    const enabledCodes = getEnabledLanguages();
    res.json({
      appName: "Kisan Mitra",
      promptVersion: PROMPT_VERSION,
      primaryModel: process.env.GEMINI_MODEL || PRIMARY_MODEL,
      hasApiKey: Boolean((process.env.GEMINI_API_KEY || "").trim()),
      rainThreshold: RAIN_THRESHOLD,
      windThreshold: WIND_THRESHOLD,
      enabledLanguages: enabledCodes.map((code) => ALL_LANGUAGES[code]),
      districts: loadDistricts(),
      knowledgePack: loadKnowledgePack(),
      demoSamples: Object.values(DEMO_SAMPLE_FILES).map((s) => ({
        id: s.id,
        labelHi: s.labelHi,
        labelEn: s.labelEn,
        imageUrl: `/api/demo-sample/${s.id}`,
      })),
    });
  });

  app.get("/api/demo-sample/:id", (req, res) => {
    const item = DEMO_SAMPLE_FILES[req.params.id];
    if (!item) {
      res.status(404).json({ error: "Demo sample not found" });
      return;
    }
    const safePath = path.resolve(DEMO_SAMPLES_DIR, path.basename(item.file));
    if (!safePath.startsWith(DEMO_SAMPLES_DIR + path.sep) || !fs.existsSync(safePath)) {
      res.status(404).json({ error: "Sample file missing" });
      return;
    }
    res.type("image/jpeg").sendFile(safePath);
  });

  app.get("/api/audio/:id", (req, res) => {
    const id = req.params.id.replace(/[^a-f0-9]/gi, "");
    const buf = audioMemoryCache.get(id);
    if (!buf) {
      res.status(404).json({ error: "Audio expired or unavailable" });
      return;
    }
    res.type("audio/mpeg").send(buf);
  });

  app.post("/api/advise", async (req, res) => {
    try {
      const body = req.body as {
        imageBase64?: string;
        mimeType?: string;
        language?: string;
        district?: string;
        question?: string;
        demoMode?: boolean;
        simulateHighRain?: boolean;
      };

      const lang: LanguageCode =
        body.language && body.language in ALL_LANGUAGES ? (body.language as LanguageCode) : "hi";
      const district = (body.district || "Nashik").trim();
      const question = (body.question || "").slice(0, 500);
      const demoMode = Boolean(body.demoMode);
      const simulateHighRain = Boolean(body.simulateHighRain);

      if (!body.imageBase64 || typeof body.imageBase64 !== "string") {
        res.status(400).json({ error: t(lang, "error_no_photo") });
        return;
      }

      const rawBase64 = body.imageBase64.includes(",")
        ? body.imageBase64.split(",")[1]
        : body.imageBase64;
      const imageBuffer = Buffer.from(rawBase64, "base64");
      if (imageBuffer.length === 0 || imageBuffer.length > 10 * 1024 * 1024) {
        res.status(400).json({ error: "Invalid image size" });
        return;
      }
      const mimeType =
        body.mimeType === "image/png" || body.mimeType === "image/jpeg" ? body.mimeType : "image/jpeg";

      // 1. Check cache
      const cacheKey = makeCacheKey(imageBuffer, lang, district);
      const cached = readDemoCache(cacheKey);
      if (cached) {
        let result: AdvisoryResult = {
          ...cached,
          flags: { ...cached.flags, used_cache: true },
        };
        if (simulateHighRain) {
          const simWeather: WeatherSummary = {
            ...result.weather_summary,
            max_rain_prob_48h: 85,
            rain_days:
              result.weather_summary.rain_days.length > 0
                ? result.weather_summary.rain_days.map((d, i) => (i === 0 ? { ...d, rain_prob: 85 } : d))
                : [{ date: "Next 48h", rain_prob: 85 }],
            available: true,
          };
          const reval = runValidator(result.reason_json as unknown as Record<string, unknown>, simWeather, result.effective_language);
          result = {
            ...result,
            reason_json: reval.data,
            weather_summary: simWeather,
            flags: {
              ...result.flags,
              ...reval.flags,
            },
          };
        }
        const audioUrl = await synthesizeGttsMp3(result.spoken_text, result.effective_language);
        result.audio_url = audioUrl;
        result.tts_failed = audioUrl === null;
        res.json(result);
        return;
      }

      if (demoMode) {
        res.status(404).json({
          error:
            "Demo mode is enabled, and no pre-cached result matched this photo/language/district. Pick one of the demo sample photos or turn off Demo mode.",
        });
        return;
      }

      const ai = getGeminiClient();
      if (!ai) {
        res.status(503).json({
          error:
            "GEMINI_API_KEY is not configured in server secrets. Configure GEMINI_API_KEY in Settings > Secrets, or turn on Demo mode in the sidebar to test with pre-cached samples.",
        });
        return;
      }

      // 2. Fetch weather
      let weatherSummary = await fetchWeather(district);
      if (simulateHighRain) {
        weatherSummary = {
          ...weatherSummary,
          max_rain_prob_48h: 85,
          available: true,
        };
      }

      // 3. Knowledge pack lookup
      const kbEntries = lookupKb(question || "tomato");

      // 4. REASON call + deterministic validation with max 1 corrective retry
      const reasonPrompt = buildReasonPrompt(lang, question, weatherSummary, kbEntries);
      let llmResp = await callGeminiWithRetryAndFallback(ai, reasonPrompt, rawBase64, mimeType, true);
      let usedFallback = llmResp.usedFallback;
      let modelUsed = llmResp.modelUsed;
      let languageRegenerated = false;

      let val = runValidator(llmResp.text, weatherSummary, lang, {
        allowScriptRetry: true,
        allowDosageRetry: true,
      });

      if (!val.valid && val.retryReason) {
        if (val.errors.some((e) => e.includes("Language script mismatch"))) {
          languageRegenerated = true;
        }
        const retryPrompt = buildReasonPrompt(lang, question, weatherSummary, kbEntries, val.retryReason);
        llmResp = await callGeminiWithRetryAndFallback(ai, retryPrompt, rawBase64, mimeType, true);
        usedFallback = usedFallback || llmResp.usedFallback;
        modelUsed = llmResp.modelUsed;
        val = runValidator(llmResp.text, weatherSummary, lang, {
          allowScriptRetry: false,
          allowDosageRetry: false,
        });
      }

      if (!val.valid) {
        val = runValidator(
          {
            crop: "unknown",
            likely_issue: "inconclusive",
            confidence: "low",
            evidence_in_photo: "",
            low_cost_treatment: [],
            do_today: t(lang, "retake_guide"),
            avoid: "",
            weather_note: "",
            when_to_consult_expert: t(lang, "expert_default"),
            kb_refs: [],
          },
          weatherSummary,
          lang,
          { allowScriptRetry: false, allowDosageRetry: false }
        );
      }

      const validIds = new Set(loadKnowledgePack().map((e) => e.id));
      val.data.kb_refs = val.data.kb_refs.filter((id) => validIds.has(id));

      const effectiveLanguage: LanguageCode = val.flags.language_regenerated ? "en" : lang;
      const effMeta = ALL_LANGUAGES[effectiveLanguage];

      // 5. SPEAK call
      let spokenText = `${val.data.likely_issue}. ${val.data.do_today} ${val.data.weather_note}`.trim();
      try {
        const speakPrompt = `Rewrite this validated crop advice JSON as a warm spoken message in ${effMeta.name} (${effMeta.script} script): 2 to 3 short sentences, friendly, no lists, no dosages, no English jargon. Start with the issue, then what to do today, then any weather warning.\n\n${JSON.stringify(val.data)}`;
        const speakResp = await callGeminiWithRetryAndFallback(ai, speakPrompt, null, mimeType, false);
        const cand = speakResp.text.trim();
        if (!containsDosage(cand) && detectScriptMatch(cand, effectiveLanguage)) {
          spokenText = cand;
        }
      } catch {
        // Keep deterministic spoken fallback
      }

      // 6. TTS
      const audioUrl = await synthesizeGttsMp3(spokenText, effectiveLanguage);

      const finalResult: AdvisoryResult = {
        reason_json: val.data,
        spoken_text: spokenText,
        audio_url: audioUrl,
        tts_failed: audioUrl === null,
        weather_summary: weatherSummary,
        model_used: modelUsed,
        effective_language: effectiveLanguage,
        flags: {
          ...val.flags,
          language_regenerated: languageRegenerated || val.flags.language_regenerated,
          used_cache: false,
          used_fallback_model: usedFallback,
        },
      };

      if (!simulateHighRain) {
        memoryCache.set(cacheKey, finalResult);
      }
      res.json(finalResult);
    } catch (err) {
      res.status(502).json({ error: `Advisory request failed: ${String(err)}` });
    }
  });

  if (process.env.NODE_ENV !== "production") {
    const vite = await createViteServer({
      server: { middlewareMode: true },
      appType: "spa",
    });
    app.use(vite.middlewares);
  } else {
    const distDir = path.join(ROOT_DIR, "dist");
    app.use(express.static(distDir));
    app.get("*", (_req, res) => {
      res.sendFile(path.join(distDir, "index.html"));
    });
  }

  app.listen(PORT, "0.0.0.0", () => {
    console.log(`Kisan Mitra server listening on http://0.0.0.0:${PORT}`);
  });
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
