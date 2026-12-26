import type { AnalyzeResponse, RiskLabel, RouteOption } from "./types/trip";

export type RouteWeatherPeaks = {
  sampled: number;
  wind_mph: number | null;
  gust_mph: number | null;
  rain_in_per_hr: number | null;
  snow_in_per_hr: number | null;
};

export function routeWeatherPeaks(route: RouteOption): RouteWeatherPeaks {
  const peaks: RouteWeatherPeaks = {
    sampled: 0,
    wind_mph: null,
    gust_mph: null,
    rain_in_per_hr: null,
    snow_in_per_hr: null,
  };

  for (const checkpoint of route.checkpoints) {
    if (checkpoint.weather.status !== "ok") {
      continue;
    }
    peaks.sampled += 1;
    peaks.wind_mph = maxNullable(peaks.wind_mph, checkpoint.weather.wind_mph);
    peaks.gust_mph = maxNullable(peaks.gust_mph, checkpoint.weather.gust_mph);
    peaks.rain_in_per_hr = maxNullable(
      peaks.rain_in_per_hr,
      checkpoint.weather.rain_in_per_hr,
    );
    peaks.snow_in_per_hr = maxNullable(
      peaks.snow_in_per_hr,
      checkpoint.weather.snow_in_per_hr,
    );
  }

  return peaks;
}

export function analysisWeatherPeaks(analysis: AnalyzeResponse): RouteWeatherPeaks {
  const merged: RouteWeatherPeaks = {
    sampled: 0,
    wind_mph: null,
    gust_mph: null,
    rain_in_per_hr: null,
    snow_in_per_hr: null,
  };

  for (const route of analysis.routes) {
    const routePeaks = routeWeatherPeaks(route);
    merged.sampled += routePeaks.sampled;
    merged.wind_mph = maxNullable(merged.wind_mph, routePeaks.wind_mph);
    merged.gust_mph = maxNullable(merged.gust_mph, routePeaks.gust_mph);
    merged.rain_in_per_hr = maxNullable(merged.rain_in_per_hr, routePeaks.rain_in_per_hr);
    merged.snow_in_per_hr = maxNullable(merged.snow_in_per_hr, routePeaks.snow_in_per_hr);
  }

  return merged;
}

export function forecastAccuracyNote(analysis: AnalyzeResponse): string {
  const peaks = analysisWeatherPeaks(analysis);
  const maxRisk = analysis.routes.reduce(
    (highest, route) => {
      const rank = riskRank(route.summary.max_risk);
      return rank > highest.rank ? { label: route.summary.max_risk, rank } : highest;
    },
    { label: "Low" as RiskLabel, rank: 1 },
  );

  if (peaks.sampled === 0) {
    return "Open-Meteo did not return a usable hourly forecast for these checkpoint ETAs.";
  }

  const peakText = [
    peaks.wind_mph !== null ? `${peaks.wind_mph.toFixed(1)} mph peak wind` : null,
    peaks.gust_mph !== null ? `${peaks.gust_mph.toFixed(1)} mph peak gust` : null,
    peaks.rain_in_per_hr !== null
      ? `${peaks.rain_in_per_hr.toFixed(2)} in/hr peak rain`
      : null,
    peaks.snow_in_per_hr !== null
      ? `${peaks.snow_in_per_hr.toFixed(2)} in/hr peak snow`
      : null,
  ]
    .filter(Boolean)
    .join(" · ");

  if (maxRisk.label === "Low") {
    return `Live Open-Meteo readings at each checkpoint ETA stay below Moderate thresholds on this departure. ${peakText}. Colors follow the PRD bands, not a flat “all clear” override.`;
  }

  return `Forecasts come from Open-Meteo at each checkpoint arrival hour for this ${analysis.load_lb.toLocaleString()} lb load. ${peakText}.`;
}

function maxNullable(current: number | null, value: number | null): number | null {
  if (value === null || Number.isNaN(value)) {
    return current;
  }
  if (current === null) {
    return value;
  }
  return Math.max(current, value);
}

function riskRank(label: string): number {
  const order = ["Unknown", "Low", "Moderate", "High", "Severe", "No Travel"];
  return order.indexOf(label);
}