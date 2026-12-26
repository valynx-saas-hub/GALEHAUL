import { useEffect, useRef, useState } from "react";

type HeatmapSliderProps = {
  hour: number;
  disabled: boolean;
  visible: boolean;
  status: string | null;
  departureUtc: string;
  timeZone: string;
  onHourChange: (hour: number) => void;
  onVisibleChange: (visible: boolean) => void;
};

export default function HeatmapSlider({
  hour,
  disabled,
  visible,
  status,
  departureUtc,
  timeZone,
  onHourChange,
  onVisibleChange,
}: HeatmapSliderProps) {
  const [draftHour, setDraftHour] = useState(hour);
  const commitTimerRef = useRef<number | null>(null);

  useEffect(() => {
    setDraftHour(hour);
  }, [hour]);

  useEffect(() => {
    return () => {
      if (commitTimerRef.current !== null) {
        window.clearTimeout(commitTimerRef.current);
      }
    };
  }, []);

  function handleHourInput(nextHour: number) {
    setDraftHour(nextHour);
    if (commitTimerRef.current !== null) {
      window.clearTimeout(commitTimerRef.current);
    }
    commitTimerRef.current = window.setTimeout(() => {
      onHourChange(nextHour);
    }, 40);
  }

  const clockLabel = heatmapClockLabel(departureUtc, draftHour, timeZone);

  return (
    <section className="heatmap-dock" aria-label="Corridor heatmap">
      <div className="heatmap-dock-head">
        <p className="heatmap-kicker">Corridor weather</p>
        <label className="heatmap-toggle">
          <input
            type="checkbox"
            checked={visible}
            disabled={disabled}
            onChange={(event) => onVisibleChange(event.target.checked)}
          />
          Show grid
        </label>
      </div>
      <label className="heatmap-slider-label">
        Hour {draftHour} · {clockLabel}
        <input
          type="range"
          min={0}
          max={48}
          step={1}
          value={draftHour}
          disabled={disabled}
          onChange={(event) => handleHourInput(Number(event.target.value))}
        />
      </label>
      <p className="field-hint">
        {status ??
          "Slider hours are relative to departure. Moving it does not recompute routes."}
      </p>
    </section>
  );
}

function heatmapClockLabel(
  departureUtc: string,
  hour: number,
  timeZone: string,
): string {
  const stamp = new Date(departureUtc).getTime() + hour * 60 * 60 * 1000;
  if (Number.isNaN(stamp)) {
    return `+${hour} h`;
  }
  try {
    return new Date(stamp).toLocaleString("en-US", {
      weekday: "short",
      hour: "numeric",
      minute: "2-digit",
      timeZone,
    });
  } catch {
    return `+${hour} h`;
  }
}
