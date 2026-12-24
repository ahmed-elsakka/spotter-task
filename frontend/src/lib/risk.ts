import type { RiskKey } from "../types";

export const RISKS: { key: RiskKey; label: string; color: string }[] = [
  { key: "low", label: "Low", color: "#2f9e78" },
  { key: "moderate", label: "Moderate", color: "#f2c230" },
  { key: "high", label: "High", color: "#f07f1b" },
  { key: "severe", label: "Severe", color: "#cf2431" },
  { key: "no_travel", label: "No Travel", color: "#5a1a78" },
];

export const riskColor = Object.fromEntries(RISKS.map((r) => [r.key, r.color])) as Record<RiskKey, string>;
export const riskLabel = Object.fromEntries(RISKS.map((r) => [r.key, r.label])) as Record<RiskKey, string>;
