import React, { useEffect, useState } from "react";
import { SlidersHorizontal, Sprout } from "lucide-react";
import { AdviceForm, type DemoSampleMeta } from "./components/AdviceForm";
import { ResultCards } from "./components/ResultCards";
import { SidebarDrawer } from "./components/SidebarDrawer";
import {
  ALL_LANGUAGES,
  PRIMARY_MODEL,
  PROMPT_VERSION,
  type AdvisoryResult,
  type DistrictInfo,
  type KnowledgeEntry,
  type LanguageCode,
  type LanguageMeta,
} from "./lib/config";
import { t } from "./lib/i18n";

interface BootstrapResponse {
  promptVersion: string;
  primaryModel: string;
  hasApiKey?: boolean;
  enabledLanguages: LanguageMeta[];
  districts: DistrictInfo[];
  knowledgePack: KnowledgeEntry[];
  demoSamples: DemoSampleMeta[];
}

export default function App() {
  const [language, setLanguage] = useState<LanguageCode>("hi");
  const [enabledLanguages, setEnabledLanguages] = useState<LanguageMeta[]>([
    ALL_LANGUAGES.hi,
    ALL_LANGUAGES.en,
  ]);
  const [districts, setDistricts] = useState<DistrictInfo[]>([
    { id: "nashik", name: "Nashik", state: "Maharashtra", latitude: 19.9975, longitude: 73.7898 },
  ]);
  const [knowledgePack, setKnowledgePack] = useState<KnowledgeEntry[]>([]);
  const [demoSamples, setDemoSamples] = useState<DemoSampleMeta[]>([]);
  const [promptVersion, setPromptVersion] = useState(PROMPT_VERSION);
  const [modelInUse, setModelInUse] = useState(PRIMARY_MODEL);

  const [selectedDistrict, setSelectedDistrict] = useState("Nashik");
  const [question, setQuestion] = useState("");
  const [imageBase64, setImageBase64] = useState<string | null>(null);
  const [mimeType, setMimeType] = useState<"image/jpeg" | "image/png">("image/jpeg");
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);

  const [demoMode, setDemoMode] = useState(false);
  const [simulateHighRain, setSimulateHighRain] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);

  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [result, setResult] = useState<AdvisoryResult | null>(null);

  useEffect(() => {
    fetch("/api/bootstrap")
      .then((r) => r.json())
      .then((data: BootstrapResponse) => {
        if (data.enabledLanguages?.length) setEnabledLanguages(data.enabledLanguages);
        if (data.districts?.length) {
          setDistricts(data.districts);
          setSelectedDistrict(data.districts[0].name);
        }
        if (data.knowledgePack) setKnowledgePack(data.knowledgePack);
        if (data.demoSamples) setDemoSamples(data.demoSamples);
        if (data.promptVersion) setPromptVersion(data.promptVersion);
        if (data.primaryModel) setModelInUse(data.primaryModel);
      })
      .catch(() => {
        // Initial fallback constants already loaded
      });
  }, []);

  const handleFileSelected = (file: File) => {
    setErrorMsg(null);
    const reader = new FileReader();
    reader.onload = () => {
      const dataUrl = String(reader.result || "");
      setImageBase64(dataUrl);
      setMimeType(file.type === "image/png" ? "image/png" : "image/jpeg");
      setPreviewUrl(dataUrl);
    };
    reader.readAsDataURL(file);
  };

  const handleSelectDemoSample = async (sample: DemoSampleMeta) => {
    setErrorMsg(null);
    const resp = await fetch(sample.imageUrl);
    const blob = await resp.blob();
    const reader = new FileReader();
    reader.onload = () => {
      const dataUrl = String(reader.result || "");
      setImageBase64(dataUrl);
      setMimeType("image/jpeg");
      setPreviewUrl(dataUrl);
    };
    reader.readAsDataURL(blob);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!imageBase64) {
      setErrorMsg(t(language, "error_no_photo"));
      return;
    }
    setLoading(true);
    setErrorMsg(null);
    try {
      const resp = await fetch("/api/advise", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          imageBase64,
          mimeType,
          language,
          district: selectedDistrict,
          question,
          demoMode,
          simulateHighRain,
        }),
      });
      const payload = await resp.json();
      if (!resp.ok) {
        setErrorMsg(payload.error || "Request failed");
        return;
      }
      const advisory = payload as AdvisoryResult;
      setResult(advisory);
      if (advisory.model_used) setModelInUse(advisory.model_used);
    } catch (err) {
      setErrorMsg(String(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#f6f7f3] text-[#162218]">
      {/* 3-zone Top Bar Contract */}
      <header className="bg-white border-b border-[#dde4db]">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-8">
          <a
            href="#top"
            className="text-lg font-bold tracking-tight text-[#162218] whitespace-nowrap shrink-0 flex items-center gap-2"
          >
            <Sprout className="w-5 h-5 text-[#1b5e20]" aria-hidden="true" />
            <span>{t(language, "app_title")}</span>
          </a>

          <nav className="hidden md:flex items-center gap-6 text-sm font-medium text-[#4b5d4e]">
            <a href="#advisory" className="hover:text-[#162218] transition-colors whitespace-nowrap shrink-0">
              {t(language, "nav_advise")}
            </a>
            <a href="#knowledge-pack" className="hover:text-[#162218] transition-colors whitespace-nowrap shrink-0">
              {t(language, "nav_kb")}
            </a>
            <a href="#safety-rules" className="hover:text-[#162218] transition-colors whitespace-nowrap shrink-0">
              {t(language, "nav_safety")}
            </a>
          </nav>

          <button
            type="button"
            onClick={() => setDrawerOpen(true)}
            className="min-h-[44px] px-4 py-2 rounded-xl border border-[#cfd8cc] bg-[#f6f7f3] hover:bg-[#e8efe6] text-xs font-semibold text-[#162218] flex items-center gap-2 whitespace-nowrap shrink-0 cursor-pointer"
          >
            <SlidersHorizontal className="w-4 h-4 text-[#1b5e20]" aria-hidden="true" />
            <span>{t(language, "sidebar_heading")}</span>
          </button>
        </div>
      </header>

      <main id="advisory" className="max-w-6xl mx-auto px-4 sm:px-6 py-6 sm:py-8">
        <div className="mb-6">
          <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-[#162218]">
            {t(language, "app_title")}
          </h1>
          <p className="mt-1 text-sm sm:text-base text-[#4b5d4e]">{t(language, "app_subtitle")}</p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* Left column: Mobile-first single column input flow */}
          <div className="lg:col-span-5">
            <AdviceForm
              language={language}
              enabledLanguages={enabledLanguages}
              districts={districts}
              demoSamples={demoSamples}
              selectedDistrict={selectedDistrict}
              question={question}
              previewUrl={previewUrl}
              loading={loading}
              onLanguageChange={setLanguage}
              onDistrictChange={setSelectedDistrict}
              onQuestionChange={setQuestion}
              onFileSelected={handleFileSelected}
              onSelectDemoSample={handleSelectDemoSample}
              onSubmit={handleSubmit}
            />
          </div>

          {/* Right column: Structured result cards or empty/error guidance */}
          <div className="lg:col-span-7 space-y-4">
            {errorMsg && (
              <div
                role="alert"
                className="rounded-2xl bg-[#fef2f2] border border-[#f5c2c2] p-4 text-sm font-medium text-[#991b1b]"
              >
                {errorMsg}
              </div>
            )}

            {result ? (
              <ResultCards result={result} knowledgePack={knowledgePack} />
            ) : (
              <div
                id="safety-rules"
                className="bg-white border border-[#d9e0d7] rounded-2xl p-6 space-y-4"
              >
                <h2 className="text-lg font-bold text-[#162218]">{t(language, "empty_state_title")}</h2>
                <p className="text-sm text-[#4b5d4e] leading-relaxed">{t(language, "empty_state_body")}</p>
                <div
                  id="knowledge-pack"
                  className="pt-4 border-t border-[#e8ede6] text-xs text-[#556658] space-y-1.5"
                >
                  <p className="font-semibold text-[#2d3d2f]">{t(language, "kb_notice_title")}</p>
                  <p>{t(language, "kb_notice_body")}</p>
                </div>
              </div>
            )}
          </div>
        </div>
      </main>

      <SidebarDrawer
        open={drawerOpen}
        language={language}
        demoMode={demoMode}
        simulateHighRain={simulateHighRain}
        promptVersion={promptVersion}
        modelInUse={modelInUse}
        onToggleDemoMode={setDemoMode}
        onToggleSimulateRain={setSimulateHighRain}
        onClose={() => setDrawerOpen(false)}
      />
    </div>
  );
}
