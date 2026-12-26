import { useEffect, useRef, useState, type ReactNode } from "react";
import {
  analyzeTrip,
  ApiError,
  apiBaseForDiagnostics,
  checkHealth,
  fetchHeatmap,
} from "./api/client";
import AppFooter from "./components/AppFooter";
import CheckpointPanel from "./components/CheckpointPanel";
import ConnectionPill from "./components/ConnectionPill";
import WorkflowSteps from "./components/WorkflowSteps";
import ForecastNote from "./components/ForecastNote";
import HeatmapSlider from "./components/HeatmapSlider";
import MapView from "./components/MapView";
import RouteCards from "./components/RouteCards";
import StatusBanner from "./components/StatusBanner";
import TripForm from "./components/TripForm";
import {
  type TripFormErrors,
  type TripFormValues,
  validateTripForm,
} from "./form";
import { defaultDepartureLocal } from "./format";
import { routeBbox } from "./map/heatmapLayer";
import { RISK_COLORS, RISK_ORDER } from "./map/riskColors";
import type {
  AnalyzeRequest,
  AnalyzeResponse,
  CheckpointSelection,
  HeatmapResponse,
  RiskLabel,
} from "./types/trip";

type HealthState = "checking" | "ok" | "down" | "unconfigured";

const LOADING_MESSAGE =
  "Resolving places, requesting routes, and scoring weather at each checkpoint ETA.";
const FAVICON_HREF = `${import.meta.env.BASE_URL}favicon.svg`;

const RISK_RANK: Record<RiskLabel, number> = {
  Unknown: 0,
  Low: 1,
  Moderate: 2,
  High: 3,
  Severe: 4,
  "No Travel": 5,
};

const DEMO_TRIPS: Array<{
  label: string;
  values: Partial<TripFormValues>;
}> = [
  {
    label: "Chicago → Denver",
    values: {
      origin: "Chicago, Illinois, United States",
      destination: "Denver, Colorado, United States",
      originCountry: "us",
      destinationCountry: "us",
      loadLb: "35000",
      intervalMiles: 25,
    },
  },
  {
    label: "Chicago → Denver · 45,000 lb",
    values: {
      origin: "Chicago, Illinois, United States",
      destination: "Denver, Colorado, United States",
      originCountry: "us",
      destinationCountry: "us",
      loadLb: "45000",
      intervalMiles: 25,
    },
  },
  {
    label: "Lahore → Islamabad",
    values: {
      origin: "Lahore, Punjab, Pakistan",
      destination: "Islamabad, Islamabad Capital Territory, Pakistan",
      originCountry: "pk",
      destinationCountry: "pk",
      loadLb: "35000",
      intervalMiles: 25,
    },
  },
  {
    label: "Buffalo → Boston · live mix",
    values: {
      origin: "Buffalo, New York, United States",
      destination: "Boston, Massachusetts, United States",
      originCountry: "us",
      destinationCountry: "us",
      loadLb: "45000",
      intervalMiles: 25,
    },
  },
];

export default function App() {
  const [health, setHealth] = useState<HealthState>("checking");
  const [values, setValues] = useState<TripFormValues>({
    origin: "",
    destination: "",
    originCountry: "",
    destinationCountry: "",
    departureLocal: defaultDepartureLocal(),
    loadLb: "35000",
    intervalMiles: 25,
  });
  const [errors, setErrors] = useState<TripFormErrors>({});
  const [analysis, setAnalysis] = useState<AnalyzeResponse | null>(null);
  const [selectedRouteId, setSelectedRouteId] = useState<string | null>(null);
  const [selection, setSelection] = useState<CheckpointSelection | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [loadingMessage, setLoadingMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const lastRequest = useRef<AnalyzeRequest | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const [retryReadyAt, setRetryReadyAt] = useState<number | null>(null);
  const [heatmap, setHeatmap] = useState<HeatmapResponse | null>(null);
  const [heatmapHour, setHeatmapHour] = useState(0);
  const [heatmapVisible, setHeatmapVisible] = useState(true);
  const [heatmapStatus, setHeatmapStatus] = useState<string | null>(null);

  function healthMessageFor(
    state: HealthState,
  ): string | null {
    if (state === "checking") {
      return import.meta.env.PROD
        ? "Connecting to the analysis API. On free hosting the first request after idle can take up to a minute."
        : "Checking analysis service.";
    }
    if (state === "down") {
      const api = apiBaseForDiagnostics();
      if (import.meta.env.DEV && !(import.meta.env.VITE_API_BASE ?? "").trim()) {
        return "Cannot reach /api/health. Start Django on port 8000 (see README) while using npm run dev, or run scripts/build_frontend.py and open http://127.0.0.1:8000.";
      }
      if ((import.meta.env.VITE_API_BASE ?? "").trim()) {
        return `Cannot reach the API (${api}). Check VITE_API_BASE, backend deploy, and CORS.`;
      }
      return `Cannot reach /api/health on this site. On Vercel set Root Directory to backend, set DJANGO_SECRET_KEY and MAPBOX_TOKEN, then redeploy. API target: ${api}.`;
    }
    return null;
  }

  useEffect(() => {
    let cancelled = false;
    const controller = new AbortController();

    async function ping() {
      if (!cancelled) {
        setHealth((current) => (current === "ok" ? "ok" : "checking"));
      }
      try {
        const status = await checkHealth(controller.signal);
        if (cancelled) {
          return;
        }
        if (!status.ok) {
          setHealth("down");
        } else if (!status.routingConfigured) {
          setHealth("unconfigured");
        } else {
          setHealth("ok");
        }
      } catch (caught: unknown) {
        if (caught instanceof DOMException && caught.name === "AbortError") {
          return;
        }
        if (!cancelled) {
          setHealth("down");
        }
      }
    }

    void ping();
    const retry = window.setInterval(() => {
      void ping();
    }, 20000);

    return () => {
      cancelled = true;
      controller.abort();
      window.clearInterval(retry);
    };
  }, []);

  useEffect(() => {
    if (!submitting) {
      return;
    }
    const slow = window.setTimeout(() => {
      setLoadingMessage(
        "Still working. A cold analysis can take extra seconds while the backend wakes.",
      );
    }, 9000);
    return () => {
      window.clearTimeout(slow);
    };
  }, [submitting]);

  useEffect(() => {
    if (!analysis) {
      setHeatmap(null);
      setHeatmapHour(0);
      setHeatmapStatus(null);
      return;
    }

    const bbox = routeBbox(analysis);
    if (!bbox) {
      setHeatmap(null);
      setHeatmapStatus("Corridor weather needs a drawn route.");
      return;
    }

    const controller = new AbortController();
    setHeatmap(null);
    setHeatmapHour(0);
    setHeatmapStatus("Loading corridor weather for the next 48 hours.");

    fetchHeatmap(
      {
        bbox,
        departure_utc: analysis.departure_utc,
        load_lb: analysis.load_lb,
        hours: 48,
      },
      controller.signal,
    )
      .then((result) => {
        setHeatmap(result);
        setHeatmapStatus(null);
      })
      .catch((caught: unknown) => {
        if (caught instanceof DOMException && caught.name === "AbortError") {
          return;
        }
        setHeatmap(null);
        setHeatmapStatus(
          caught instanceof ApiError
            ? caught.message
            : "Corridor weather did not load. Routes are still usable.",
        );
      });

    return () => {
      controller.abort();
    };
  }, [analysis]);

  async function runAnalysis(payload: AnalyzeRequest) {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    lastRequest.current = payload;
    setSubmitting(true);
    setLoadingMessage(LOADING_MESSAGE);
    setError(null);

    try {
      const result = await analyzeTrip(payload, controller.signal);
      setAnalysis(result);
      setSelectedRouteId(result.recommendation.route_id);
      setSelection(worstCheckpoint(result, result.recommendation.route_id));
      setHealth("ok");
    } catch (caught) {
      if (caught instanceof DOMException && caught.name === "AbortError") {
        return;
      }
      if (caught instanceof ApiError) {
        setError(caught.message);
        if (caught.field && isFormField(caught.field)) {
          setErrors((current) => ({
            ...current,
            [fieldName(caught.field!)]: caught.message,
          }));
        }
        if (caught.status === 0) {
          setHealth("down");
        }
        if (caught.status === 429) {
          const waitMs = (caught.retryAfter && caught.retryAfter > 0 ? caught.retryAfter : 60) * 1000;
          setRetryReadyAt(Date.now() + waitMs);
        }
      } else {
        setError("The analysis request failed. Retry with the same trip.");
      }
    } finally {
      if (abortRef.current === controller) {
        setSubmitting(false);
        setLoadingMessage(null);
      }
    }
  }

  function handleSubmit() {
    if (retryReadyAt && Date.now() < retryReadyAt) {
      const seconds = Math.max(1, Math.ceil((retryReadyAt - Date.now()) / 1000));
      setError(`Too many requests. Wait about ${seconds} seconds.`);
      return;
    }
    const nextErrors = validateTripForm(values);
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) {
      setError("Fix the highlighted trip fields.");
      return;
    }

    void runAnalysis({
      origin: values.origin.trim(),
      destination: values.destination.trim(),
      origin_country: values.originCountry,
      destination_country: values.destinationCountry,
      departure_local: values.departureLocal,
      load_lb: Number(values.loadLb),
      interval_miles: values.intervalMiles,
    });
  }

  async function refreshHealthConnection() {
    setHealth("checking");
    setError(null);
    try {
      const status = await checkHealth();
      if (!status.ok) {
        setHealth("down");
        return;
      }
      if (!status.routingConfigured) {
        setHealth("unconfigured");
        return;
      }
      setHealth("ok");
    } catch {
      setHealth("down");
    }
  }

  function handleRetry() {
    if (retryReadyAt && Date.now() < retryReadyAt) {
      const seconds = Math.max(1, Math.ceil((retryReadyAt - Date.now()) / 1000));
      setError(`Too many requests. Wait about ${seconds} seconds.`);
      return;
    }
    setRetryReadyAt(null);
    if (lastRequest.current) {
      void runAnalysis(lastRequest.current);
      return;
    }
    handleSubmit();
  }

  function applyDemo(partial: Partial<TripFormValues>) {
    setValues((current) => ({
      ...current,
      ...partial,
      departureLocal: current.departureLocal || defaultDepartureLocal(),
    }));
    setErrors({});
    setError(null);
  }

  return (
    <div className="app-shell">
      <a className="skip-link" href="#trip-map">
        Skip to map
      </a>
      <header className="topbar">
        <div className="topbar-main">
          <div className="brand-lockup">
            <img src={FAVICON_HREF} alt="" width="40" height="40" />
            <div>
              <p className="kicker">Galehaul</p>
              <h1>Weather-aware truck routing</h1>
            </div>
          </div>
          <ConnectionPill health={health} />
        </div>
        <p className="lede">
          Compare up to three overland driving routes using weather at arrival,
          gross weight, and travel time. Ferries and ocean crossings are not supported.
        </p>
      </header>

      <div className={analysis ? "workspace has-analysis" : "workspace"}>
        <div className="rail">
        <aside className="planner">
          <WorkflowSteps
            hasAnalysis={Boolean(analysis)}
            hasSelection={Boolean(selection)}
          />
          <div className="planner-section">
            <h2 className="section-legend planner-heading">Quick start</h2>
          <div className="demo-row" aria-label="Example trips">
            {DEMO_TRIPS.map((trip) => (
              <button
                key={trip.label}
                type="button"
                className="preset-chip"
                disabled={submitting}
                onClick={() => applyDemo(trip.values)}
              >
                {trip.label}
              </button>
            ))}
          </div>
          </div>

          <StatusBanner
            health={health}
            healthMessage={healthMessageFor(health)}
            loadingMessage={loadingMessage}
            error={error}
            onRetry={error ? handleRetry : undefined}
            onRetryHealth={
              health === "down" ? () => void refreshHealthConnection() : undefined
            }
          />

          {analysis ? (
            <ResourceSection title="Results">
              <section className="resolved">
                <p>
                  <strong>Origin. </strong>
                  {analysis.resolved.origin.label}
                </p>
                <p>
                  <strong>Destination. </strong>
                  {analysis.resolved.destination.label}
                </p>
                <p className="resolved-meta">
                  {analysis.load_lb.toLocaleString()} lb · every {analysis.interval_miles}{" "}
                  miles · departs {analysis.resolved.origin.timezone}
                  {analysis.cache_hit ? " · cached analysis" : ""}
                </p>
              </section>
              <ForecastNote analysis={analysis} />
              <RouteCards
                analysis={analysis}
                selectedRouteId={selectedRouteId ?? analysis.recommendation.route_id}
                onSelect={(routeId) => {
                  setSelectedRouteId(routeId);
                  setSelection(worstCheckpoint(analysis, routeId));
                }}
              />
              <a className="ghost-button show-map" href="#trip-map">
                Show route map
              </a>
            </ResourceSection>
          ) : null}

          <ResourceSection title={analysis ? "Change trip" : "Plan your trip"}>
          <TripForm
            values={values}
            errors={errors}
            disabled={health !== "ok"}
            blockedReason={
              health === "checking"
                ? "Waiting for the analysis API to respond."
                : health === "down"
                  ? "Fix the API connection above, then analyze."
                  : health === "unconfigured"
                    ? "Server routing is not configured (MAPBOX_TOKEN)."
                    : null
            }
            submitting={submitting}
            onChange={(next) => {
              setValues(next);
              setErrors({});
            }}
            onSubmit={handleSubmit}
            onSwap={() =>
              setValues((current) => ({
                ...current,
                origin: current.destination,
                destination: current.origin,
                originCountry: current.destinationCountry,
                destinationCountry: current.originCountry,
              }))
            }
          />
          </ResourceSection>

          {analysis ? null : (
            <p className="empty-copy">
              Load an example trip or start typing a city. Choose a match, then
              analyze. Galehaul never invents a third route.
            </p>
          )}
        </aside>
        </div>

        <div className="map-stage" id="trip-map">
          <MapView
            analysis={analysis}
            selectedRouteId={selectedRouteId}
            selection={selection}
            heatmapHour={
              heatmapVisible
                ? (heatmap?.hours.find((item) => item.hour_offset === heatmapHour) ??
                  null)
                : null
            }
            onSelectCheckpoint={(next) => {
              setSelectedRouteId(next.routeId);
              setSelection(next);
            }}
          />
          {analysis ? (
            <HeatmapSlider
              hour={heatmapHour}
              disabled={!heatmap}
              visible={heatmapVisible}
              status={heatmapStatus}
              departureUtc={analysis.departure_utc}
              timeZone={analysis.resolved.origin.timezone}
              onHourChange={setHeatmapHour}
              onVisibleChange={setHeatmapVisible}
            />
          ) : null}
          <ul className="legend" aria-label="Risk colors">
            {RISK_ORDER.map((label) => (
              <li key={label}>
                <span
                  className="legend-swatch"
                  style={{ background: RISK_COLORS[label] }}
                />
                {label}
              </li>
            ))}
          </ul>
        </div>

        {analysis ? (
          <aside className="inspect-dock">
            <CheckpointPanel
              analysis={analysis}
              selectedRouteId={selectedRouteId ?? analysis.recommendation.route_id}
              selection={selection}
              onSelect={(next) => {
                setSelectedRouteId(next.routeId);
                setSelection(next);
              }}
            />
          </aside>
        ) : null}
      </div>

      <AppFooter />
    </div>
  );
}

function ResourceSection({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <section className="planner-section">
      <h2 className="section-legend planner-heading">{title}</h2>
      {children}
    </section>
  );
}

function isFormField(field: string): boolean {
  return (
    field === "origin" ||
    field === "destination" ||
    field === "origin_country" ||
    field === "destination_country" ||
    field === "departure_local" ||
    field === "load_lb" ||
    field === "interval_miles"
  );
}

function worstCheckpoint(
  analysis: AnalyzeResponse,
  routeId: string,
): CheckpointSelection | null {
  const route =
    analysis.routes.find((item) => item.route_id === routeId) ?? analysis.routes[0];
  if (!route || route.checkpoints.length === 0) {
    return null;
  }
  let chosen = route.checkpoints[route.checkpoints.length - 1];
  for (const checkpoint of route.checkpoints) {
    if (RISK_RANK[checkpoint.risk.overall] > RISK_RANK[chosen.risk.overall]) {
      chosen = checkpoint;
    }
  }
  return { routeId: route.route_id, index: chosen.index };
}

function fieldName(field: string): keyof TripFormValues {
  if (field === "departure_local") {
    return "departureLocal";
  }
  if (field === "load_lb") {
    return "loadLb";
  }
  if (field === "interval_miles") {
    return "intervalMiles";
  }
  if (field === "destination") {
    return "destination";
  }
  if (field === "origin_country") {
    return "originCountry";
  }
  if (field === "destination_country") {
    return "destinationCountry";
  }
  return "origin";
}
