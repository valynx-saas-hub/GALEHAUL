import { formatDuration, formatLocalEta, formatMiles, formatNumber, readableReason } from "../format";
import { RISK_COLORS } from "../map/riskColors";
import type { AnalyzeResponse, RouteOption } from "../types/trip";
import { routeWeatherPeaks } from "../weatherSummary";

type RouteCardsProps = {
  analysis: AnalyzeResponse;
  selectedRouteId: string;
  onSelect: (routeId: string) => void;
};

export default function RouteCards({
  analysis,
  selectedRouteId,
  onSelect,
}: RouteCardsProps) {
  const recommended = analysis.routes.find(
    (route) => route.route_id === analysis.recommendation.route_id,
  );

  return (
    <section className="route-cards" aria-label="Route options">
      <div
        className={
          analysis.recommendation.unsafe
            ? "recommendation-callout is-unsafe"
            : "recommendation-callout"
        }
      >
        <p className="recommendation-kicker">
          {analysis.recommendation.unsafe ? "Unsafe trip" : "Recommendation"}
        </p>
        <p className="reason recommendation-reason">
          {readableReason(analysis.recommendation.reason, analysis.routes)}
          {analysis.recommendation.unsafe
            ? " Every option includes No Travel miles."
            : ""}
        </p>
      </div>
      <p className="route-count">
        {analysis.route_count === 1
          ? "Mapbox returned 1 driving route for this trip."
          : `Mapbox returned ${analysis.route_count} driving routes for this trip.`}
      </p>
      {analysis.routes.map((route) => {
        const isRecommended = route.route_id === analysis.recommendation.route_id;
        const selected = route.route_id === selectedRouteId;
        const arrival = route.checkpoints.at(-1)?.eta_local;
        const peaks = routeWeatherPeaks(route);
        return (
          <button
            key={route.route_id}
            type="button"
            className={selected ? "route-card is-selected" : "route-card"}
            onClick={() => onSelect(route.route_id)}
          >
            <span className="route-card-head">
              <strong>{route.label}</strong>
              {isRecommended ? (
                <span className="recommended-mark">
                  {analysis.recommendation.unsafe ? "Least-bad route" : "Recommended"}
                </span>
              ) : null}
            </span>
            <span className="route-meta">
              {formatMiles(route.distance_miles)} · {formatDuration(route.duration_minutes)}
              {arrival ? ` · arrives ${formatLocalEta(arrival)}` : ""}
              {route.summary.average_risk !== null
                ? ` · avg risk ${route.summary.average_risk.toFixed(2)}`
                : ""}
            </span>
            <RiskBar route={route} />
            <span className="risk-miles">
              <MileStat label="No Travel" miles={route.summary.no_travel_miles} />
              <MileStat label="Severe" miles={route.summary.severe_miles} />
              <MileStat label="High" miles={route.summary.high_miles} />
              <MileStat label="Moderate" miles={route.summary.moderate_miles} />
              <MileStat label="Low" miles={route.summary.low_miles} />
              {route.summary.unknown_miles > 0 ? (
                <MileStat label="Unknown" miles={route.summary.unknown_miles} />
              ) : null}
            </span>
            <span className="route-max">
              Highest risk on this route:{" "}
              <em style={{ color: RISK_COLORS[route.summary.max_risk] }}>
                {route.summary.max_risk}
              </em>
            </span>
            {peaks.sampled > 0 ? (
              <span className="route-peaks">
                Peak ETA forecast · wind {formatNumber(peaks.wind_mph, 1, "mph")} · gust{" "}
                {formatNumber(peaks.gust_mph, 1, "mph")} · rain{" "}
                {formatNumber(peaks.rain_in_per_hr, 2, "in/hr")} · snow{" "}
                {formatNumber(peaks.snow_in_per_hr, 2, "in/hr")}
              </span>
            ) : null}
          </button>
        );
      })}
      {recommended && recommended.summary.unknown_miles > 0 ? (
        <p className="partial-note">
          Some checkpoints have no forecast for their ETA. Those miles are
          reported as Unknown and left out of average risk.
        </p>
      ) : null}
    </section>
  );
}

function RiskBar({ route }: { route: RouteOption }) {
  const total =
    route.summary.no_travel_miles +
    route.summary.severe_miles +
    route.summary.high_miles +
    route.summary.moderate_miles +
    route.summary.low_miles +
    route.summary.unknown_miles;
  if (total <= 0) {
    return null;
  }
  const parts = [
    ["No Travel", route.summary.no_travel_miles],
    ["Severe", route.summary.severe_miles],
    ["High", route.summary.high_miles],
    ["Moderate", route.summary.moderate_miles],
    ["Low", route.summary.low_miles],
    ["Unknown", route.summary.unknown_miles],
  ] as const;
  return (
    <span className="risk-bar" aria-hidden="true">
      {parts.map(([label, miles]) =>
        miles > 0 ? (
          <span
            key={label}
            style={{
              width: `${(miles / total) * 100}%`,
              background: RISK_COLORS[label],
            }}
          />
        ) : null,
      )}
    </span>
  );
}

function MileStat({ label, miles }: { label: string; miles: number }) {
  return (
    <span>
      {label} {miles.toFixed(1)}
    </span>
  );
}
