import type { AnalyzeResponse, HeatmapHour, LonLat } from "../types/trip";
import { RISK_COLORS } from "./riskColors";

export type HeatmapFeatureCollection = {
  type: "FeatureCollection";
  features: Array<{
    type: "Feature";
    geometry: { type: "Point"; coordinates: LonLat };
    properties: {
      risk: string;
      color: string;
    };
  }>;
};

export function routeBbox(
  analysis: AnalyzeResponse,
): [number, number, number, number] | null {
  let minLon = Infinity;
  let minLat = Infinity;
  let maxLon = -Infinity;
  let maxLat = -Infinity;
  let seen = false;

  for (const route of analysis.routes) {
    for (const [lon, lat] of route.geometry.coordinates) {
      seen = true;
      minLon = Math.min(minLon, lon);
      minLat = Math.min(minLat, lat);
      maxLon = Math.max(maxLon, lon);
      maxLat = Math.max(maxLat, lat);
    }
  }

  if (!seen || minLon >= maxLon || minLat >= maxLat) {
    return null;
  }
  return [minLon, minLat, maxLon, maxLat];
}

export function heatmapCellRadiusPx(
  project: (lonLat: LonLat) => { x: number; y: number },
  hour: HeatmapHour | null,
): number {
  if (!hour || hour.points.length < 2) {
    return 12;
  }
  const lats = [...new Set(hour.points.map((point) => point.lat))].sort(
    (a, b) => a - b,
  );
  const lons = [...new Set(hour.points.map((point) => point.lon))].sort(
    (a, b) => a - b,
  );
  const sample = hour.points[0];
  const lonStep = lons.length > 1 ? lons[1] - lons[0] : 0.4;
  const latStep = lats.length > 1 ? lats[1] - lats[0] : 0.4;
  const origin = project([sample.lon, sample.lat]);
  const east = project([sample.lon + lonStep, sample.lat]);
  const north = project([sample.lon, sample.lat + latStep]);
  const cell = Math.min(
    Math.abs(east.x - origin.x),
    Math.abs(north.y - origin.y),
  );
  return Math.max(8, Math.min(42, cell * 0.72));
}

export function buildHeatmapCollection(
  hour: HeatmapHour | null,
): HeatmapFeatureCollection {
  if (!hour) {
    return { type: "FeatureCollection", features: [] };
  }
  return {
    type: "FeatureCollection",
    features: hour.points.map((point) => ({
      type: "Feature",
      geometry: { type: "Point", coordinates: [point.lon, point.lat] },
      properties: {
        risk: point.risk,
        color: RISK_COLORS[point.risk],
      },
    })),
  };
}
