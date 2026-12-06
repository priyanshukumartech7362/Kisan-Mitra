import React from "react";
import { X } from "lucide-react";
import type { LanguageCode } from "../lib/config";
import { t } from "../lib/i18n";

interface SidebarDrawerProps {
  open: boolean;
  language: LanguageCode;
  demoMode: boolean;
  simulateHighRain: boolean;
  promptVersion: string;
  modelInUse: string;
  onToggleDemoMode: (val: boolean) => void;
  onToggleSimulateRain: (val: boolean) => void;
  onClose: () => void;
}

export const SidebarDrawer: React.FC<SidebarDrawerProps> = ({
  open,
  language,
  demoMode,
  simulateHighRain,
  promptVersion,
  modelInUse,
  onToggleDemoMode,
  onToggleSimulateRain,
  onClose,
}) => {
  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/40" role="dialog" aria-modal="true" aria-label={t(language, "sidebar_heading")}>
      <div className="w-full max-w-sm bg-white h-full p-6 shadow-xl flex flex-col justify-between overflow-y-auto">
        <div className="space-y-6">
          <div className="flex items-center justify-between border-b border-[#e5ebe3] pb-4">
            <h2 className="text-lg font-bold text-[#162218]">{t(language, "sidebar_heading")}</h2>
            <button
              type="button"
              onClick={onClose}
              aria-label="Close settings"
              className="min-h-[44px] min-w-[44px] flex items-center justify-center rounded-xl hover:bg-[#f1f5ef] text-[#162218]"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          <label className="flex items-center justify-between gap-4 p-3 rounded-xl border border-[#d9e0d7] cursor-pointer">
            <span className="text-sm font-medium text-[#162218]">{t(language, "sidebar_demo")}</span>
            <input
              type="checkbox"
              checked={demoMode}
              onChange={(e) => onToggleDemoMode(e.target.checked)}
              className="w-5 h-5 accent-[#1b5e20]"
            />
          </label>

          <label className="flex items-center justify-between gap-4 p-3 rounded-xl border border-[#d9e0d7] cursor-pointer">
            <span className="text-sm font-medium text-[#162218]">{t(language, "sidebar_rain_sim")}</span>
            <input
              type="checkbox"
              checked={simulateHighRain}
              onChange={(e) => onToggleSimulateRain(e.target.checked)}
              className="w-5 h-5 accent-[#1b5e20]"
            />
          </label>

          <div className="space-y-2 text-sm text-[#354638] pt-2 border-t border-[#e5ebe3]">
            <div>
              <span className="font-semibold">{t(language, "sidebar_prompt")}:</span>{" "}
              <span className="font-mono">{promptVersion}</span>
            </div>
            <div>
              <span className="font-semibold">{t(language, "sidebar_model")}:</span>{" "}
              <span className="font-mono">{modelInUse}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
