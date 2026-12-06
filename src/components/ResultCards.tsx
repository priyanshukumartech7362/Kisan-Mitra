import React, { useState } from "react";
import { Volume2, Square, AlertTriangle, PhoneCall } from "lucide-react";
import { ALL_LANGUAGES, type AdvisoryResult, type KnowledgeEntry, type LanguageCode } from "../lib/config";
import { t } from "../lib/i18n";

interface ResultCardsProps {
  result: AdvisoryResult;
  knowledgePack: KnowledgeEntry[];
}

export const ResultCards: React.FC<ResultCardsProps> = ({ result, knowledgePack }) => {
  const [speaking, setSpeaking] = useState(false);
  const lang: LanguageCode = result.effective_language || "hi";
  const r = result.reason_json;
  const flags = result.flags;

  const confColor =
    r.confidence === "high"
      ? "text-[#1b5e20]"
      : r.confidence === "medium"
        ? "text-[#8a5200]"
        : "text-[#b71c1c]";

  const confLabel = t(lang, `conf_${r.confidence}`);

  const handleBrowserSpeech = () => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
    if (speaking) {
      window.speechSynthesis.cancel();
      setSpeaking(false);
      return;
    }
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(result.spoken_text);
    utter.lang = ALL_LANGUAGES[lang].speechBcp47;
    utter.onend = () => setSpeaking(false);
    utter.onerror = () => setSpeaking(false);
    setSpeaking(true);
    window.speechSynthesis.speak(utter);
  };

  const weatherWarn = flags.rain_override || flags.wind_flag || flags.weather_unavailable;
  const usedKb = new Set(r.kb_refs || []);

  const runtimeNotes: string[] = [];
  if (flags.used_cache) runtimeNotes.push(t(lang, "flag_cache"));
  if (flags.used_fallback_model) runtimeNotes.push(t(lang, "flag_fallback"));
  if (flags.language_regenerated) runtimeNotes.push(t(lang, "flag_lang_fallback"));

  return (
    <div className="space-y-4" data-testid="advisory-results">
      {/* 1. Diagnosis */}
      <section className="bg-white border border-[#d9e0d7] rounded-2xl p-5">
        <p className="text-xs font-semibold text-[#4b5d4e] mb-1">{t(lang, "card_diagnosis")}</p>
        <h2 className="text-xl font-bold text-[#162218]">
          {r.crop} — {r.likely_issue}
        </h2>

        {/* Audio player directly below diagnosis */}
        <div className="mt-4 pt-4 border-t border-[#e8ede6]">
          <p className="text-xs font-semibold text-[#4b5d4e] mb-2">{t(lang, "audio_heading")}</p>
          {result.audio_url ? (
            <audio controls src={result.audio_url} className="w-full" aria-label={t(lang, "audio_heading")} />
          ) : (
            <div className="flex flex-wrap items-center gap-3">
              <button
                type="button"
                onClick={handleBrowserSpeech}
                className="min-h-[44px] px-4 py-2 rounded-xl bg-[#eef3ec] hover:bg-[#e1eae0] text-[#162218] text-sm font-semibold flex items-center gap-2 transition-colors"
              >
                {speaking ? <Square className="w-4 h-4" /> : <Volume2 className="w-4 h-4 text-[#1b5e20]" />}
                {speaking ? t(lang, "stop_voice") : t(lang, "play_voice")}
              </button>
              {result.tts_failed && (
                <span className="text-xs text-[#556658]">{t(lang, "tts_unavailable")}</span>
              )}
            </div>
          )}
          {result.spoken_text && (
            <p className="mt-2.5 text-sm text-[#354638] leading-relaxed">{result.spoken_text}</p>
          )}
        </div>
      </section>

      {/* 2. Confidence */}
      <section className="bg-white border border-[#d9e0d7] rounded-2xl p-5">
        <p className="text-xs font-semibold text-[#4b5d4e] mb-1">{t(lang, "card_confidence")}</p>
        <p className={`text-base font-bold ${confColor}`}>
          {confLabel} ({r.confidence})
        </p>
      </section>

      {/* 3. Evidence */}
      <section className="bg-white border border-[#d9e0d7] rounded-2xl p-5">
        <p className="text-xs font-semibold text-[#4b5d4e] mb-1">{t(lang, "card_evidence")}</p>
        <p className="text-sm sm:text-base text-[#162218] leading-relaxed">{r.evidence_in_photo || "—"}</p>
      </section>

      {/* 4. Do today (+ low-cost steps when confidence allows) */}
      <section
        className={`rounded-2xl p-5 border ${
          flags.low_confidence ? "bg-[#fff8e6] border-[#e6c677]" : "bg-white border-[#d9e0d7]"
        }`}
      >
        <p className="text-xs font-semibold text-[#4b5d4e] mb-1">{t(lang, "card_do_today")}</p>
        <p className="text-sm sm:text-base text-[#162218] leading-relaxed font-medium">{r.do_today}</p>
        {r.low_cost_treatment && r.low_cost_treatment.length > 0 && (
          <ul className="mt-3 list-disc pl-5 space-y-1.5 text-sm text-[#243326]">
            {r.low_cost_treatment.map((step, i) => (
              <li key={i}>{step}</li>
            ))}
          </ul>
        )}
      </section>

      {/* 5. Avoid */}
      <section className="bg-white border border-[#d9e0d7] rounded-2xl p-5">
        <p className="text-xs font-semibold text-[#4b5d4e] mb-1">{t(lang, "card_avoid")}</p>
        <p className="text-sm sm:text-base text-[#162218] leading-relaxed">{r.avoid || "—"}</p>
      </section>

      {/* 6. Weather */}
      <section
        className={`rounded-2xl p-5 border ${
          weatherWarn ? "bg-[#fff8e6] border-[#e6c677]" : "bg-white border-[#d9e0d7]"
        }`}
      >
        <div className="flex items-center gap-2 mb-1">
          {weatherWarn && <AlertTriangle className="w-4 h-4 text-[#8a5200]" aria-hidden="true" />}
          <p className="text-xs font-semibold text-[#4b5d4e]">{t(lang, "card_weather")}</p>
        </div>
        <p className="text-sm sm:text-base text-[#162218] leading-relaxed">{r.weather_note}</p>
        {result.weather_summary.available && result.weather_summary.rain_days.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-4 text-xs text-[#4b5d4e] tabular-nums">
            {result.weather_summary.rain_days.map((day, idx) => (
              <span key={day.date}>
                {day.date}: {day.rain_prob}% rain
                {result.weather_summary.temp_max_c[idx] !== undefined
                  ? ` · ${Math.round(result.weather_summary.temp_max_c[idx])}°C`
                  : ""}
              </span>
            ))}
          </div>
        )}
      </section>

      {/* 7. Ask an expert */}
      <section className="bg-white border border-[#d9e0d7] rounded-2xl p-5">
        <div className="flex items-center gap-2 mb-1">
          <PhoneCall className="w-4 h-4 text-[#1b5e20]" aria-hidden="true" />
          <p className="text-xs font-semibold text-[#4b5d4e]">{t(lang, "card_expert")}</p>
        </div>
        <p className="text-sm sm:text-base text-[#162218] leading-relaxed">{r.when_to_consult_expert}</p>
      </section>

      {runtimeNotes.length > 0 && (
        <p className="text-xs text-[#556658] px-1">{runtimeNotes.join(" · ")}</p>
      )}

      {/* Disclaimer */}
      <div className="rounded-xl bg-[#eef2ec] border border-[#cfd8cc] p-4 text-xs sm:text-sm text-[#2f3d30] leading-relaxed">
        {t(lang, "disclaimer")}
      </div>

      {/* Knowledge-pack verification list */}
      <details className="rounded-xl bg-white border border-[#d9e0d7] p-4 text-xs text-[#3a4a3c]">
        <summary className="font-semibold cursor-pointer text-sm text-[#162218]">
          {t(lang, "kb_notice_title")}
        </summary>
        <p className="mt-2 mb-3 text-[#4b5d4e]">{t(lang, "kb_notice_body")}</p>
        <ul className="space-y-2">
          {knowledgePack.map((entry) => (
            <li key={entry.id} className="border-t border-[#eef2ec] pt-2">
              <span className="font-semibold text-[#162218]">{entry.id}</span>
              {usedKb.has(entry.id) && <span className="ml-2 font-semibold text-[#1b5e20]">[cited]</span>}
              <span> — {entry.issue}</span>
              <div className="text-[#556658]">
                Status: {entry.status} · {entry.source_note}
              </div>
            </li>
          ))}
        </ul>
      </details>
    </div>
  );
};
