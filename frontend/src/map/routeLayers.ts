import type { AnalyzeResponse, Checkpoint, LonLat, RouteOption } from "../types/trip";
import { RISK_COLORS } from "./riskColors";

export type RouteFeatureCollection = {
  type: "FeatureCollection";
  features: RouteFeature[];
};

export type CheckpointFeatureCollection = {
  type: "FeatureCollection";
  features: CheckpointFeature[];
};

type RouteFeature = {
  type: "Feature";
  geometry: { type: "LineString"; coordinates: LonLat[] };
  properties: {
    routeId: string;
    label: string;
    risk: string;
    color: string;
    recommended: number;
    selected: number;
  };
};

type CheckpointFeature = {
  type: "Feature";
  geometry: { type: "Point"; coordinates: LonLat };
  properties: {
    routeId: string;
    index: number;
    mile: number;
    risk: string;
    color: string;
    recommended: number;
    selected: number;
    inspected: number;
  };
};

export function buildSegmentCollection(
  analysis: AnalyzeResponse,
  selectedRouteId: string,
): RouteFeatureCollection {
  const recommendedId = analysis.recommendation.route_id;
  const features: RouteFeature[] = [];

  const ordered = [...analysis.routes].sort((left, right) => {
    const leftRank = rankRoute(left.route_id, selectedRouteId, recommendedId);
    const rightRank = rankRoute(right.route_id, selectedRouteId, recommendedId);
    return leftRank - rightRank;
  });

  for (const route of ordered) {
    features.push(...segmentsForRoute(route, selectedRouteId, recommendedId));
  }

  return { type: "FeatureCollection", features };
}

export function buildCheckpointCollection(
  analysis: AnalyzeResponse,
  selectedRouteId: string,
  inspected: { routeId: string; index: number } | null,
): CheckpointFeatureCollection {
  const recommendedId = analysis.recommendation.route_id;
  const features: CheckpointFeature[] = [];

  for (const route of analysis.routes) {
    for (const checkpoint of route.checkpoints) {
      features.push({
        type: "Feature",
        geometry: { type: "Point", coordinates: [checkpoint.lon, checkpoint.lat] },
        properties: {
          routeId: route.route_id,
          index: checkpoint.index,
          mile: checkpoint.mile,
          risk: checkpoint.risk.overall,
          color: RISK_COLORS[checkpoint.risk.overall],
          recommended: route.route_id === recommendedId ? 1 : 0,
          selected: route.route_id === selectedRouteId ? 1 : 0,
          inspected:
            inspected?.routeId === route.route_id && inspected.index === checkpoint.index
              ? 1
              : 0,
        },
      });
    }
  }

  return { type: "FeatureCollection", features };
}

export function routeBounds(routes: RouteOption[]): [LonLat, LonLat] | null {
  let minLon = Infinity;
  let minLat = Infinity;
  let maxLon = -Infinity;
  let maxLat = -Infinity;
  let seen = false;

  for (const route of routes) {
    for (const [lon, lat] of route.geometry.coordinates) {
      seen = true;
      minLon = Math.min(minLon, lon);
      minLat = Math.min(minLat, lat);
      maxLon = Math.max(maxLon, lon);
      maxLat = Math.max(maxLat, lat);
    }
  }

  if (!seen) {
    return null;
  }
  return [
    [minLon, minLat],
    [maxLon, maxLat],
  ];
}

function segmentsForRoute(
  route: RouteOption,
  selectedRouteId: string,
  recommendedId: string,
): RouteFeature[] {
  const coordinates = route.geometry.coordinates;
  if (coordinates.length < 2) {
    return [];
  }

  const indices = nearestIndices(coordinates, route.checkpoints);
  const features: RouteFeature[] = [];

  for (let i = 0; i < route.checkpoints.length - 1; i += 1) {
    const start = indices[i];
    const end = Math.max(start + 1, indices[i + 1]);
    const slice = coordinates.slice(start, end + 1);
    if (slice.length < 2) {
      continue;
    }
    const risk = route.checkpoints[i].risk.overall;
    features.push({
      type: "Feature",
      geometry: { type: "LineString", coordinates: slice },
      properties: {
        routeId: route.route_id,
        label: route.label,
        risk,
        color: RISK_COLORS[risk],
        recommended: route.route_id === recommendedId ? 1 : 0,
        selected: route.route_id === selectedRouteId ? 1 : 0,
      },
    });
  }

  return features;
}

function nearestIndices(coordinates: LonLat[], checkpoints: Checkpoint[]): number[] {
  const indices: number[] = [];
  let floor = 0;

  for (const checkpoint of checkpoints) {
    let best = floor;
    let bestDistance = Infinity;
    for (let i = floor; i < coordinates.length; i += 1) {
      const distance = squaredDistance(coordinates[i], [checkpoint.lon, checkpoint.lat]);
      if (distance < bestDistance) {
        bestDistance = distance;
        best = i;
      }
    }
    indices.push(best);
    floor = best;
  }

  if (indices.length > 0) {
    indices[indices.length - 1] = coordinates.length - 1;
    indices[0] = 0;
  }
  return indices;
}

function squaredDistance(left: LonLat, right: LonLat): number {
  const dLon = left[0] - right[0];
  const dLat = left[1] - right[1];
  return dLon * dLon + dLat * dLat;
}

function rankRoute(routeId: string, selectedRouteId: string, recommendedId: string): number {
  if (routeId === selectedRouteId && routeId === recommendedId) {
    return 3;
  }
  if (routeId === recommendedId) {
    return 2;
  }
  if (routeId === selectedRouteId) {
    return 1;
  }
  return 0;
}
