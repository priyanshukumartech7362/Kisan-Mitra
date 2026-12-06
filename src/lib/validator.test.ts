import test from "node:test";
import assert from "node:assert/strict";
import { containsDosage, detectScriptMatch, runValidator } from "./validator";
import type { WeatherSummary } from "./config";

const dryWeather: WeatherSummary = {
  max_rain_prob_48h: 15,
  rain_days: [{ date: "2026-12-06", rain_prob: 15 }],
  temp_max_c: [30],
  wind_max_kmh: [9],
  available: true,
};

function sampleEn(overrides: Record<string, unknown> = {}) {
  return {
    crop: "Tomato",
    likely_issue: "Early Blight",
    confidence: "medium",
    evidence_in_photo: "Brown target-like spots on lower leaves.",
    low_cost_treatment: ["Remove infected lower leaves."],
    do_today: "Water near root zone in morning.",
    avoid: "Avoid evening overhead watering.",
    weather_note: "Clear sky.",
    when_to_consult_expert: "Call 1551 or visit KVK if spots spread.",
    kb_refs: ["tomato_early_blight"],
    ...overrides,
  };
}

test("dosage regex catches English and Hindi units but ignores 1551 and rain %", () => {
  assert.equal(containsDosage("Spray 2 ml per litre"), true);
  assert.equal(containsDosage("500 ग्राम प्रति एकड़ छिड़काव"), true);
  assert.equal(containsDosage("Call 1551 for KVK help"), false);
  assert.equal(containsDosage("Rain probability is 75% over 48 hours"), false);
  assert.equal(containsDosage("Wind speed 18 km/h"), false);
});

test("rain override replaces spray advice when rain > 60%", () => {
  const rainy: WeatherSummary = { ...dryWeather, max_rain_prob_48h: 80 };
  const res = runValidator(sampleEn({ do_today: "Spray organic extract today" }), rainy, "en");
  assert.equal(res.valid, true);
  assert.equal(res.flags.rain_override, true);
  assert.match(res.data.do_today.toLowerCase(), /do not spray/);
});

test("low confidence gate clears treatment and provides retake guide", () => {
  const res = runValidator(sampleEn({ confidence: "low" }), dryWeather, "en");
  assert.equal(res.valid, true);
  assert.equal(res.flags.low_confidence, true);
  assert.deepEqual(res.data.low_cost_treatment, []);
  assert.match(res.data.when_to_consult_expert, /1551/);
});

test("script detection matches Hindi Devanagari and English Latin", () => {
  assert.equal(detectScriptMatch("टमाटर के पत्ते पर धब्बे हैं", "hi"), true);
  assert.equal(detectScriptMatch("Tomato leaves show spots", "hi"), false);
  assert.equal(detectScriptMatch("Tomato leaves show spots", "en"), true);
});
