export type LanguageCode = "hi" | "en" | "mr" | "pa";

export interface LanguageMeta {
  code: LanguageCode;
  name: string;
  nativeName: string;
  script: "devanagari" | "latin" | "gurmukhi";
  ttsLang: string;
  speechBcp47: string;
}

export const PROMPT_VERSION = "v1.0.0";
export const RAIN_THRESHOLD = 60;
export const WIND_THRESHOLD = 15;
export const PRIMARY_MODEL = "gemini-4-hydrogen";
export const FALLBACK_MODEL = "gemini-3.1-flash-lite";

export const ALL_LANGUAGES: Record<LanguageCode, LanguageMeta> = {
  hi: { code: "hi", name: "Hindi", nativeName: "हिन्दी", script: "devanagari", ttsLang: "hi", speechBcp47: "hi-IN" },
  en: { code: "en", name: "English", nativeName: "English", script: "latin", ttsLang: "en", speechBcp47: "en-IN" },
  mr: { code: "mr", name: "Marathi", nativeName: "मराठी", script: "devanagari", ttsLang: "mr", speechBcp47: "mr-IN" },
  pa: { code: "pa", name: "Punjabi", nativeName: "ਪੰਜਾਬੀ", script: "gurmukhi", ttsLang: "pa", speechBcp47: "pa-IN" },
};

export interface DistrictInfo {
  id: string;
  name: string;
  state: string;
  latitude: number;
  longitude: number;
}

export interface WeatherSummary {
  max_rain_prob_48h: number;
  rain_days: Array<{ date: string; rain_prob: number }>;
  temp_max_c: number[];
  wind_max_kmh: number[];
  available: boolean;
}

export interface ReasonJson {
  crop: string;
  likely_issue: string;
  confidence: "low" | "medium" | "high";
  evidence_in_photo: string;
  low_cost_treatment: string[];
  do_today: string;
  avoid: string;
  weather_note: string;
  when_to_consult_expert: string;
  kb_refs: string[];
}

export interface AdvisoryFlags {
  low_confidence: boolean;
  rain_override: boolean;
  wind_flag: boolean;
  language_regenerated: boolean;
  used_cache: boolean;
  used_fallback_model: boolean;
  weather_unavailable: boolean;
}

export interface AdvisoryResult {
  reason_json: ReasonJson;
  spoken_text: string;
  audio_url: string | null;
  weather_summary: WeatherSummary;
  model_used: string;
  effective_language: LanguageCode;
  flags: AdvisoryFlags;
  tts_failed?: boolean;
}

export interface KnowledgeEntry {
  id: string;
  crop: string;
  issue: string;
  symptoms: string[];
  low_cost_steps: string[];
  chemical_guidance: string;
  status: string;
  source_note: string;
}
