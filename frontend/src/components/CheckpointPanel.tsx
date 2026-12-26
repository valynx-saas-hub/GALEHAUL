import { useEffect, useRef } from "react";
import { formatLocalEta, formatNumber } from "../format";
import { RISK_COLORS } from "../map/riskColors";
import type { AnalyzeResponse, CheckpointSelection } from "../types/trip";

type CheckpointPanelProps = {
  analysis: AnalyzeResponse;
  selectedRouteId: string;
  selection: CheckpointSelection | null;
  onSelect: (selection: CheckpointSelection) => void;
};

export default function CheckpointPanel({
  analysis,
  selectedRouteId,
  selection,
  onSelect,
}: CheckpointPanelProps) {
  const listRef = useRef<HTMLOListElement | null>(null);
  const route =
    analysis.routes.find((item) => item.route_id === selectedRouteId) ??
    analysis.routes[0];

  const checkpoint = route && selection
    ? route.checkpoints.find((item) => item.index === selection.index)
    : null;
  const selectedIndex = checkpoint?.index ?? -1;

  useEffect(() => {
    const active = listRef.current?.querySelector(".checkpoint-row.is-active");
    active?.scrollIntoView({ block: "nearest" });
  }, [selection, selectedRouteId]);

  if (!route) {
    return null;
  }

  function move(delta: number) {
    if (!checkpoint) {
      return;
    }
    const nextIndex = checkpoint.index + delta;
    const next = route.checkpoints.find((item) => item.index === nextIndex);
    if (next) {
      onSelect({ routeId: route.route_id, index: next.index });
    }
  }

  return (
    <section className="checkpoint-panel">
      <h2 className="planner-heading">Checkpoints · {route.label}</h2>
      <p className="field-hint">
        Click a row or a map marker. Weather is the forecast hour nearest arrival,
        not the weather at departure. The worst checkpoint on this route opens first.
      </p>
      <ol className="checkpoint-list" ref={listRef}>
        {route.checkpoints.map((item) => {
          const active = selection?.index === item.index && selection.routeId === route.route_id;
          return (
            <li key={item.index}>
              <button
                type="button"
                className={active ? "checkpoint-row is-active" : "checkpoint-row"}
                onClick={() => onSelect({ routeId: route.route_id, index: item.index })}
              >
                <span>mi {item.mile.toFixed(1)}</span>
                <span>{formatLocalEta(item.eta_local)}</span>
                <span style={{ color: RISK_COLORS[item.risk.overall] }}>
                  {item.risk.overall}
                </span>
              </button>
            </li>
          );
        })}
      </ol>

      {!checkpoint ? (
        <p>Select a checkpoint to read wind, rain, snow, and local ETA.</p>
      ) : (
        <>
          <div className="checkpoint-nav">
            <button
              type="button"
              className="ghost-button"
              disabled={selectedIndex <= 0}
              onClick={() => move(-1)}
            >
              Previous mile
            </button>
            <button
              type="button"
              className="ghost-button"
              disabled={selectedIndex >= route.checkpoints.length - 1}
              onClick={() => move(1)}
            >
              Next mile
            </button>
          </div>
          <CheckpointDetail checkpoint={checkpoint} />
        </>
      )}
    </section>
  );
}

function CheckpointDetail({
  checkpoint,
}: {
  checkpoint: AnalyzeResponse["routes"][number]["checkpoints"][number];
}) {
  const unknown = checkpoint.weather.status !== "ok";
  return (
    <div className="checkpoint-detail">
      <p className="checkpoint-eta">
        Mile {checkpoint.mile.toFixed(1)} · arrives {formatLocalEta(checkpoint.eta_local)}{" "}
        local
      </p>
      {unknown ? (
        <p className="partial-note">
          Forecast weather is unavailable for this ETA. Risk is Unknown.
        </p>
      ) : null}
      <dl className="weather-grid">
        <div>
          <dt>Wind</dt>
          <dd>{formatNumber(checkpoint.weather.wind_mph, 1, "mph")}</dd>
          <dd className="risk-line" style={{ color: RISK_COLORS[checkpoint.risk.wind] }}>
            {checkpoint.risk.wind}
          </dd>
        </div>
        <div>
          <dt>Gusts</dt>
          <dd>{formatNumber(checkpoint.weather.gust_mph, 1, "mph")}</dd>
        </div>
        <div>
          <dt>Rain</dt>
          <dd>{formatNumber(checkpoint.weather.rain_in_per_hr, 2, "in/hr")}</dd>
          <dd className="risk-line" style={{ color: RISK_COLORS[checkpoint.risk.rain] }}>
            {checkpoint.risk.rain}
          </dd>
        </div>
        <div>
          <dt>Snow</dt>
          <dd>{formatNumber(checkpoint.weather.snow_in_per_hr, 2, "in/hr")}</dd>
          <dd className="risk-line" style={{ color: RISK_COLORS[checkpoint.risk.snow] }}>
            {checkpoint.risk.snow}
          </dd>
        </div>
      </dl>
      <p className="overall-risk">
        Overall risk{" "}
        <strong style={{ color: RISK_COLORS[checkpoint.risk.overall] }}>
          {checkpoint.risk.overall}
        </strong>
      </p>
    </div>
  );
}
