export type RiskLabel =
  | "Low"
  | "Moderate"
  | "High"
  | "Severe"
  | "No Travel"
  | "Unknown";

export type LonLat = [number, number];

export type LineStringGeometry = {
  type: "LineString";
  coordinates: LonLat[];
};

export type Place = {
  label: string;
  lat: number;
  lon: number;
  timezone: string;
};

export type CheckpointWeather = {
  wind_mph: number | null;
  gust_mph: number | null;
  rain_in_per_hr: number | null;
  snow_in_per_hr: number | null;
  source_hour_utc: string | null;
  status: "ok" | "unknown" | string;
};

export type CheckpointRisk = {
  wind: RiskLabel;
  rain: RiskLabel;
  snow: RiskLabel;
  overall: RiskLabel;
};

export type Checkpoint = {
  index: number;
  mile: number;
  lat: number;
  lon: number;
  eta_utc: string;
  eta_local: string;
  weather: CheckpointWeather;
  risk: CheckpointRisk;
  segment_miles: number;
};

export type RouteSummary = {
  no_travel_miles: number;
  severe_miles: number;
  high_miles: number;
  moderate_miles: number;
  low_miles: number;
  unknown_miles: number;
  average_risk: number | null;
  max_risk: RiskLabel;
  has_no_travel: boolean;
};

export type RouteOption = {
  route_id: string;
  label: string;
  distance_miles: number;
  duration_minutes: number;
  geometry: LineStringGeometry;
  summary: RouteSummary;
  checkpoints: Checkpoint[];
};

export type AnalyzeResponse = {
  request_id: string;
  cache_hit: boolean;
  resolved: {
    origin: Place;
    destination: Place;
  };
  departure_utc: string;
  interval_miles: number;
  load_lb: number;
  route_count: number;
  recommendation: {
    route_id: string;
    unsafe: boolean;
    reason: string;
  };
  routes: RouteOption[];
};

export type AnalyzeRequest = {
  origin: string;
  destination: string;
  origin_country?: string;
  destination_country?: string;
  departure_local: string;
  load_lb: number;
  interval_miles: 10 | 25 | 50;
};

export type PlaceSuggestion = {
  label: string;
  lat: number;
  lon: number;
};

export type ApiErrorBody = {
  error: {
    code: string;
    message: string;
    field?: string;
  };
};

export type CheckpointSelection = {
  routeId: string;
  index: number;
};

export type HeatmapPoint = {
  lat: number;
  lon: number;
  risk: RiskLabel;
  wind_mph: number | null;
  rain_in_per_hr: number | null;
  snow_in_per_hr: number | null;
};

export type HeatmapHour = {
  hour_offset: number;
  points: HeatmapPoint[];
};

export type HeatmapRequest = {
  bbox: [number, number, number, number];
  departure_utc: string;
  load_lb: number;
  hours: 48;
};

export type HeatmapResponse = {
  request_id: string;
  cache_hit: boolean;
  bbox: [number, number, number, number];
  departure_utc: string;
  load_lb: number;
  grid_size: number;
  hours: HeatmapHour[];
};
