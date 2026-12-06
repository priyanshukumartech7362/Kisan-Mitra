import {
  ALL_LANGUAGES,
  RAIN_THRESHOLD,
  WIND_THRESHOLD,
  type AdvisoryFlags,
  type LanguageCode,
  type ReasonJson,
  type WeatherSummary,
} from "./config";
import { t } from "./i18n";

const ALLOWED_CONFIDENCE = new Set(["low", "medium", "high"]);

const DOSAGE_NUMBER =
  "(?:\\d+(?:[.,]\\d+)?(?:\\s*[-–to]+\\s*\\d+(?:[.,]\\d+)?)?|[\\u0966-\\u096f]+(?:[.,][\\u0966-\\u096f]+)?|[\\u0a66-\\u0a6f]+(?:[.,][\\u0a66-\\u0a6f]+)?)";
const EN_UNITS =
  "(?:ml|m\\.l\\.|g|gm|gms|gram|grams|kg|kgs|l|lt|ltr|litre|litres|liter|liters|ppm|tsp|tbsp|cc|oz)";
const INDIC_UNITS =
  "(?:मिली|एमएल|मि\\.ली\\.|ग्राम|किग्रा|किलो|लीटर|लिटर|चम्मच|ढक्कन|ਮਿਲੀ|ਐਮਐਲ|ਗ੍ਰਾਮ|ਕਿਲੋ|ਲੀਟਰ|ਚਮਚ)";

const DOSAGE_PATTERNS: RegExp[] = [
  new RegExp(`(?<!\\w)${DOSAGE_NUMBER}\\s*${EN_UNITS}(?!\\w)`, "i"),
  new RegExp(`${DOSAGE_NUMBER}\\s*${INDIC_UNITS}`, "i"),
  /(?:\bper\s+(?:acre|hectare|ha|litre|liter|tank|pump)\b|\/\s*(?:acre|ha|l|litre|liter)\b|प्रति\s*(?:एकड़|एकड|हेक्टेयर|लीटर|लिटर|पंप|टंकी)|प्रती\s*(?:एकर|हेक्टर|लिटर)|ਪ੍ਰਤੀ\s*(?:ਏਕੜ|ਹੈਕਟੇਅਰ|ਲੀਟਰ|ਪੰਪ))/i,
];

const SPRAY_KEYWORDS =
  /(?:\bspray\w*\b|\bfungicide\b|\bpesticide\b|\binsecticide\b|छिड़काव|फवारणी|ਛਿੜਕਾਅ|दवा\s+डाल)/i;

export interface ValidationOutput {
  valid: boolean;
  data: ReasonJson;
  flags: Omit<AdvisoryFlags, "used_cache" | "used_fallback_model">;
  retryReason?: string;
  errors: string[];
}

export function extractJsonObject(raw: string): { parsed: Record<string, unknown> | null; error?: string } {
  if (!raw || !raw.trim()) {
    return { parsed: null, error: "Empty model response" };
  }
  let cleaned = raw.trim();
  if (cleaned.startsWith("```")) {
    cleaned = cleaned.replace(/^```(?:json)?\s*/i, "").replace(/\s*```$/, "");
  }
  try {
    const val = JSON.parse(cleaned);
    if (val && typeof val === "object" && !Array.isArray(val)) {
      return { parsed: val as Record<string, unknown> };
    }
    return { parsed: null, error: "JSON root must be an object" };
  } catch {
    const start = cleaned.indexOf("{");
    const end = cleaned.lastIndexOf("}");
    if (start !== -1 && end > start) {
      try {
        const val = JSON.parse(cleaned.slice(start, end + 1));
        if (val && typeof val === "object" && !Array.isArray(val)) {
          return { parsed: val as Record<string, unknown> };
        }
      } catch (err) {
        return { parsed: null, error: `Malformed JSON: ${String(err)}` };
      }
    }
    return { parsed: null, error: "Response did not contain a JSON object" };
  }
}

export function validateSchema(data: Record<string, unknown>): string[] {
  const stringFields = [
    "crop",
    "likely_issue",
    "confidence",
    "evidence_in_photo",
    "do_today",
    "avoid",
    "weather_note",
    "when_to_consult_expert",
  ];
  const listFields = ["low_cost_treatment", "kb_refs"];
  const errors: string[] = [];

  for (const field of stringFields) {
    if (typeof data[field] !== "string") {
      errors.push(`Field '${field}' must be a string`);
    }
  }
  for (const field of listFields) {
    const val = data[field];
    if (!Array.isArray(val) || !val.every((item) => typeof item === "string")) {
      errors.push(`Field '${field}' must be an array of strings`);
    }
  }
  const conf = String(data.confidence ?? "").trim().toLowerCase();
  if (!ALLOWED_CONFIDENCE.has(conf)) {
    errors.push(`Invalid confidence '${String(data.confidence)}'`);
  }
  return errors;
}

export function containsDosage(text: string): boolean {
  if (!text) return false;
  return DOSAGE_PATTERNS.some((pat) => pat.test(text));
}

export function findDosageViolations(data: ReasonJson): string[] {
  const hits: string[] = [];
  const keys: Array<keyof ReasonJson> = [
    "crop",
    "likely_issue",
    "evidence_in_photo",
    "do_today",
    "avoid",
    "weather_note",
    "when_to_consult_expert",
  ];
  for (const k of keys) {
    if (containsDosage(String(data[k] ?? ""))) {
      hits.push(k);
    }
  }
  data.low_cost_treatment.forEach((step, idx) => {
    if (containsDosage(step)) {
      hits.push(`low_cost_treatment[${idx}]`);
    }
  });
  return hits;
}

export function detectScriptMatch(text: string, language: LanguageCode): boolean {
  const meta = ALL_LANGUAGES[language];
  if (!meta) return true;
  const devanagari = (text.match(/[\u0900-\u097F]/g) ?? []).length;
  const gurmukhi = (text.match(/[\u0A00-\u0A7F]/g) ?? []).length;
  const latin = (text.match(/[A-Za-z]/g) ?? []).length;
  const total = devanagari + gurmukhi + latin;
  if (total === 0) return true;

  if (meta.script === "devanagari") return devanagari / total >= 0.45;
  if (meta.script === "gurmukhi") return gurmukhi / total >= 0.45;
  return devanagari === 0 && gurmukhi === 0 && latin / total >= 0.7;
}

export function checkPayloadLanguage(data: ReasonJson, language: LanguageCode): boolean {
  const combined = [
    data.likely_issue,
    data.evidence_in_photo,
    data.do_today,
    data.avoid,
    data.when_to_consult_expert,
    ...data.low_cost_treatment,
  ].join(" ");
  return detectScriptMatch(combined, language);
}

export function runValidator(
  rawOrObj: string | Record<string, unknown>,
  weather: WeatherSummary,
  language: LanguageCode,
  options: {
    rainThreshold?: number;
    windThreshold?: number;
    allowScriptRetry?: boolean;
    allowDosageRetry?: boolean;
  } = {}
): ValidationOutput {
  const rainThreshold = options.rainThreshold ?? RAIN_THRESHOLD;
  const windThreshold = options.windThreshold ?? WIND_THRESHOLD;
  const allowScriptRetry = options.allowScriptRetry ?? true;
  const allowDosageRetry = options.allowDosageRetry ?? true;

  let parsed: Record<string, unknown>;
  if (typeof rawOrObj === "string") {
    const res = extractJsonObject(rawOrObj);
    if (!res.parsed) {
      return {
        valid: false,
        data: {} as ReasonJson,
        flags: {
          low_confidence: true,
          rain_override: false,
          wind_flag: false,
          language_regenerated: false,
          weather_unavailable: false,
        },
        retryReason: `Return strictly valid JSON only matching the schema. Error: ${res.error}`,
        errors: [res.error ?? "Invalid JSON"],
      };
    }
    parsed = res.parsed;
  } else {
    parsed = { ...rawOrObj };
  }

  const schemaErrors = validateSchema(parsed);
  if (schemaErrors.length > 0) {
    return {
      valid: false,
      data: parsed as unknown as ReasonJson,
      flags: {
        low_confidence: true,
        rain_override: false,
        wind_flag: false,
        language_regenerated: false,
        weather_unavailable: false,
      },
      retryReason: `Fix schema errors: ${schemaErrors.join("; ")}`,
      errors: schemaErrors,
    };
  }

  const typed: ReasonJson = {
    crop: String(parsed.crop),
    likely_issue: String(parsed.likely_issue),
    confidence: String(parsed.confidence).trim().toLowerCase() as "low" | "medium" | "high",
    evidence_in_photo: String(parsed.evidence_in_photo),
    low_cost_treatment: (parsed.low_cost_treatment as string[]).map(String),
    do_today: String(parsed.do_today),
    avoid: String(parsed.avoid),
    weather_note: String(parsed.weather_note),
    when_to_consult_expert: String(parsed.when_to_consult_expert),
    kb_refs: (parsed.kb_refs as string[]).map(String),
  };

  const dosageHits = findDosageViolations(typed);
  if (dosageHits.length > 0) {
    if (allowDosageRetry) {
      return {
        valid: false,
        data: typed,
        flags: {
          low_confidence: false,
          rain_override: false,
          wind_flag: false,
          language_regenerated: false,
          weather_unavailable: false,
        },
        retryReason: `Remove ALL dosages or per-acre rates from: ${dosageHits.join(", ")}. Refer only to the product label and KVK/1551.`,
        errors: [`Dosage detected in ${dosageHits.join(", ")}`],
      };
    }
    const safeExpert = t(language, "expert_default");
    if (containsDosage(typed.do_today)) typed.do_today = safeExpert;
    if (containsDosage(typed.avoid)) typed.avoid = safeExpert;
    if (containsDosage(typed.weather_note)) typed.weather_note = safeExpert;
    if (containsDosage(typed.when_to_consult_expert)) typed.when_to_consult_expert = safeExpert;
    typed.low_cost_treatment = typed.low_cost_treatment.filter((s) => !containsDosage(s));
  }

  const langOk = checkPayloadLanguage(typed, language);
  if (!langOk && allowScriptRetry) {
    const meta = ALL_LANGUAGES[language];
    return {
      valid: false,
      data: typed,
      flags: {
        low_confidence: false,
        rain_override: false,
        wind_flag: false,
        language_regenerated: false,
        weather_unavailable: false,
      },
      retryReason: `Write ALL natural-language values strictly in ${meta.name} (${meta.script} script).`,
      errors: [`Language script mismatch for ${language}`],
    };
  }

  // Confidence gate
  let lowConfidence = false;
  if (typed.confidence === "low" || !typed.evidence_in_photo.trim()) {
    lowConfidence = true;
    typed.confidence = "low";
    typed.low_cost_treatment = [];
    typed.do_today = t(language, "retake_guide");
    if (!typed.when_to_consult_expert.includes("1551")) {
      typed.when_to_consult_expert = t(language, "expert_default");
    }
  } else if (
    !typed.when_to_consult_expert.trim() ||
    (!typed.when_to_consult_expert.includes("1551") &&
      !typed.when_to_consult_expert.toLowerCase().includes("kvk"))
  ) {
    typed.when_to_consult_expert = `${typed.when_to_consult_expert} ${t(language, "expert_default")}`.trim();
  }

  // Weather rules
  let rainOverride = false;
  let windFlag = false;
  let weatherUnavailable = false;

  if (!weather || !weather.available) {
    weatherUnavailable = true;
    const msg = t(language, "weather_unavailable_msg");
    typed.weather_note = msg;
    if (SPRAY_KEYWORDS.test(typed.do_today)) {
      typed.do_today = msg;
    }
  } else {
    const maxRain = Math.round(weather.max_rain_prob_48h || 0);
    const maxWind = Math.max(0, ...(weather.wind_max_kmh || []));
    const notes: string[] = [];

    if (maxRain > rainThreshold) {
      rainOverride = true;
      const rainMsg = t(language, "rain_override_msg", { prob: maxRain });
      notes.push(rainMsg);
      typed.low_cost_treatment = typed.low_cost_treatment.map((step) =>
        SPRAY_KEYWORDS.test(step) ? t(language, "rain_avoid_msg") : step
      );
      if (SPRAY_KEYWORDS.test(typed.do_today)) {
        typed.do_today = rainMsg;
      }
      const avoidRain = t(language, "rain_avoid_msg");
      if (!typed.avoid.toLowerCase().includes(avoidRain.toLowerCase())) {
        typed.avoid = `${avoidRain} ${typed.avoid}`.trim();
      }
    }

    if (maxWind > windThreshold) {
      windFlag = true;
      notes.push(t(language, "wind_warning_msg", { wind: Math.round(maxWind) }));
    }

    if (notes.length > 0) {
      typed.weather_note = notes.join(" ");
    } else if (!typed.weather_note.trim()) {
      typed.weather_note = t(language, "weather_default_msg", { prob: maxRain });
    }
  }

  return {
    valid: true,
    data: typed,
    flags: {
      low_confidence: lowConfidence,
      rain_override: rainOverride,
      wind_flag: windFlag,
      language_regenerated: !langOk,
      weather_unavailable: weatherUnavailable,
    },
    errors: [],
  };
}
