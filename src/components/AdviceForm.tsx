import React, { useRef, useState } from "react";
import { Camera, Mic, MicOff, Upload } from "lucide-react";
import { ALL_LANGUAGES, type DistrictInfo, type LanguageCode, type LanguageMeta } from "../lib/config";
import { t } from "../lib/i18n";

export interface DemoSampleMeta {
  id: string;
  labelHi: string;
  labelEn: string;
  imageUrl: string;
}

interface AdviceFormProps {
  language: LanguageCode;
  enabledLanguages: LanguageMeta[];
  districts: DistrictInfo[];
  demoSamples: DemoSampleMeta[];
  selectedDistrict: string;
  question: string;
  previewUrl: string | null;
  loading: boolean;
  onLanguageChange: (lang: LanguageCode) => void;
  onDistrictChange: (district: string) => void;
  onQuestionChange: (q: string) => void;
  onFileSelected: (file: File) => void;
  onSelectDemoSample: (sample: DemoSampleMeta) => void;
  onSubmit: (e: React.FormEvent) => void;
}

interface SpeechRecognitionInstance {
  lang: string;
  interimResults: boolean;
  maxAlternatives: number;
  onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

export const AdviceForm: React.FC<AdviceFormProps> = ({
  language,
  enabledLanguages,
  districts,
  demoSamples,
  selectedDistrict,
  question,
  previewUrl,
  loading,
  onLanguageChange,
  onDistrictChange,
  onQuestionChange,
  onFileSelected,
  onSelectDemoSample,
  onSubmit,
}) => {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const recognitionRef = useRef<SpeechRecognitionInstance | null>(null);
  const [listening, setListening] = useState(false);

  const speechSupported =
    typeof window !== "undefined" &&
    ("SpeechRecognition" in window || "webkitSpeechRecognition" in window);

  const toggleVoiceInput = () => {
    if (!speechSupported) return;
    if (listening && recognitionRef.current) {
      recognitionRef.current.stop();
      setListening(false);
      return;
    }
    const win = window as unknown as {
      SpeechRecognition?: new () => SpeechRecognitionInstance;
      webkitSpeechRecognition?: new () => SpeechRecognitionInstance;
    };
    const RecCtor = win.SpeechRecognition || win.webkitSpeechRecognition;
    if (!RecCtor) return;
    const rec = new RecCtor();
    rec.lang = ALL_LANGUAGES[language].speechBcp47;
    rec.interimResults = false;
    rec.maxAlternatives = 1;
    rec.onresult = (event) => {
      const transcript = event.results?.[0]?.[0]?.transcript || "";
      if (transcript) {
        onQuestionChange(transcript);
      }
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    recognitionRef.current = rec;
    setListening(true);
    rec.start();
  };

  return (
    <form
      onSubmit={onSubmit}
      className="bg-white border border-[#d9e0d7] rounded-2xl p-5 sm:p-6 space-y-5"
    >
      {/* 1. Language */}
      <div>
        <label htmlFor="km-language" className="block text-sm font-semibold text-[#2d3d2f] mb-2">
          {t(language, "language_label")}
        </label>
        <div className="grid grid-cols-2 gap-2" role="group" aria-label={t(language, "language_label")}>
          {enabledLanguages.map((langOpt) => {
            const active = langOpt.code === language;
            return (
              <button
                key={langOpt.code}
                type="button"
                onClick={() => onLanguageChange(langOpt.code)}
                className={`min-h-[44px] px-4 py-2 rounded-xl text-sm font-semibold border transition-colors whitespace-nowrap ${
                  active
                    ? "bg-[#1b5e20] text-white border-[#1b5e20]"
                    : "bg-[#f6f7f3] text-[#162218] border-[#cfd8cc] hover:bg-[#eaf0e8]"
                }`}
              >
                {langOpt.nativeName} ({langOpt.name})
              </button>
            );
          })}
        </div>
      </div>

      {/* 2. Photo upload */}
      <div>
        <span id="km-photo-label" className="block text-sm font-semibold text-[#2d3d2f] mb-1.5">
          {t(language, "photo_label")}
        </span>
        <p className="text-xs text-[#4b5d4e] mb-2.5">{t(language, "photo_help")}</p>

        <input
          id="km-photo-upload"
          ref={fileInputRef}
          type="file"
          accept="image/jpeg,image/png,image/jpg"
          aria-hidden="true"
          tabIndex={-1}
          className="hidden"
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) onFileSelected(file);
          }}
        />

        <button
          type="button"
          aria-labelledby="km-photo-label"
          onClick={() => fileInputRef.current?.click()}
          className="w-full min-h-[124px] rounded-xl border-2 border-dashed border-[#b6c5b3] bg-[#f8faf6] hover:bg-[#eff4ec] transition-colors flex flex-col items-center justify-center p-4 text-center cursor-pointer"
        >
          {previewUrl ? (
            <img
              src={previewUrl}
              alt="Selected crop leaf"
              className="max-h-56 w-auto rounded-lg object-contain"
              referrerPolicy="no-referrer"
            />
          ) : (
            <div className="flex flex-col items-center gap-2 text-[#2f4532]">
              <div className="w-11 h-11 rounded-full bg-[#e4ece2] flex items-center justify-center">
                <Camera className="w-5 h-5 text-[#1b5e20]" aria-hidden="true" />
              </div>
              <span className="text-sm font-semibold flex items-center gap-1.5">
                <Upload className="w-4 h-4" aria-hidden="true" />
                {t(language, "photo_label")}
              </span>
            </div>
          )}
        </button>

        {demoSamples.length > 0 && (
          <div className="mt-3">
            <p className="text-xs font-medium text-[#4b5d4e] mb-2">
              {t(language, "demo_presets_label")}
            </p>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
              {demoSamples.map((sample) => {
                const label = language === "hi" || language === "mr" ? sample.labelHi : sample.labelEn;
                return (
                  <button
                    key={sample.id}
                    type="button"
                    onClick={() => onSelectDemoSample(sample)}
                    className="group rounded-xl border border-[#cfd8cc] bg-[#f6f7f3] hover:bg-[#e8efe6] hover:border-[#1b5e20] p-1.5 text-left transition-colors cursor-pointer flex flex-col gap-1.5"
                  >
                    <div className="w-full aspect-[4/3] rounded-lg overflow-hidden bg-[#e4ece2]">
                      <img
                        src={sample.imageUrl}
                        alt={label}
                        referrerPolicy="no-referrer"
                        className="w-full h-full object-cover group-hover:scale-[1.03] transition-transform"
                      />
                    </div>
                    <span className="text-[11px] leading-tight font-semibold text-[#1f3021] px-0.5 line-clamp-2">
                      {label}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>
        )}
      </div>

      {/* 3. Question */}
      <div>
        <label htmlFor="km-question" className="block text-sm font-semibold text-[#2d3d2f] mb-1.5">
          {t(language, "question_label")}
        </label>
        <div className="flex gap-2">
          <input
            id="km-question"
            type="text"
            value={question}
            onChange={(e) => onQuestionChange(e.target.value)}
            placeholder={t(language, "question_placeholder")}
            className="flex-1 min-h-[44px] px-3.5 py-2 rounded-xl border border-[#cfd8cc] bg-white text-sm text-[#162218] focus:outline-none focus:ring-2 focus:ring-[#1b5e20]"
          />
          {speechSupported && (
            <button
              type="button"
              onClick={toggleVoiceInput}
              aria-label={listening ? t(language, "mic_listening") : t(language, "mic_button")}
              className={`min-h-[44px] min-w-[44px] px-3 rounded-xl border flex items-center justify-center transition-colors ${
                listening
                  ? "bg-[#b71c1c] text-white border-[#b71c1c]"
                  : "bg-[#f6f7f3] text-[#1b5e20] border-[#cfd8cc] hover:bg-[#e8efe6]"
              }`}
            >
              {listening ? <MicOff className="w-5 h-5" /> : <Mic className="w-5 h-5" />}
            </button>
          )}
        </div>
      </div>

      {/* 4. District */}
      <div>
        <label htmlFor="km-district" className="block text-sm font-semibold text-[#2d3d2f] mb-1.5">
          {t(language, "district_label")}
        </label>
        <select
          id="km-district"
          value={selectedDistrict}
          onChange={(e) => onDistrictChange(e.target.value)}
          className="w-full min-h-[44px] px-3.5 py-2 rounded-xl border border-[#cfd8cc] bg-white text-sm text-[#162218] focus:outline-none focus:ring-2 focus:ring-[#1b5e20]"
        >
          {districts.map((d) => (
            <option key={d.id} value={d.name}>
              {d.name} ({d.state})
            </option>
          ))}
        </select>
      </div>

      {/* 5. Large primary CTA */}
      <button
        type="submit"
        disabled={loading}
        className="w-full min-h-[52px] px-6 py-3 rounded-xl bg-[#1b5e20] hover:bg-[#144718] disabled:opacity-60 text-white text-base font-bold transition-colors cursor-pointer whitespace-nowrap"
      >
        {loading ? t(language, "loading_text") : t(language, "submit_button")}
      </button>
    </form>
  );
};
