import type { RiskLabel } from "../types/trip";

export const RISK_COLORS: Record<RiskLabel, string> = {
  Low: "#3d6b4f",
  Moderate: "#b0892e",
  High: "#c46b2c",
  Severe: "#8f3d24",
  "No Travel": "#6b1d1d",
  Unknown: "#7a6f62",
};

export const RISK_ORDER: RiskLabel[] = [
  "Low",
  "Moderate",
  "High",
  "Severe",
  "No Travel",
  "Unknown",
];
