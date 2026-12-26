import type { FormEvent } from "react";
import type { TripFormErrors, TripFormValues } from "../form";
import PlaceField from "./PlaceField";

type TripFormProps = {
  values: TripFormValues;
  errors: TripFormErrors;
  disabled: boolean;
  blockedReason?: string | null;
  submitting: boolean;
  onChange: (values: TripFormValues) => void;
  onSubmit: () => void;
  onSwap: () => void;
};

const LOAD_PRESETS = [
  { lb: "28000", label: "28,000" },
  { lb: "35000", label: "35,000" },
  { lb: "40001", label: "40,001" },
  { lb: "45000", label: "45,000" },
];

export default function TripForm({
  values,
  errors,
  disabled,
  blockedReason,
  submitting,
  onChange,
  onSubmit,
  onSwap,
}: TripFormProps) {
  const complete =
    values.origin.trim().length >= 2 &&
    values.destination.trim().length >= 2 &&
    values.departureLocal.trim().length > 0 &&
    values.loadLb.trim().length > 0;

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!complete || disabled || submitting) {
      return;
    }
    onSubmit();
  }

  const blocked = Boolean(blockedReason);

  return (
    <form className="trip-form" onSubmit={handleSubmit} noValidate>
      <fieldset className="form-section" disabled={submitting}>
        <legend className="section-legend">Corridor</legend>
      <PlaceField
        label="Origin"
        name="origin"
        country={values.originCountry}
        value={values.origin}
        placeholder="City, address, or postal code"
        error={errors.origin}
        disabled={submitting}
        onCountryChange={(originCountry) => onChange({ ...values, originCountry })}
        onValueChange={(origin) => onChange({ ...values, origin })}
      />

      <div className="swap-row">
        <button
          type="button"
          className="ghost-button"
          disabled={submitting}
          onClick={onSwap}
        >
          Swap origin and destination
        </button>
      </div>

      <PlaceField
        label="Destination"
        name="destination"
        country={values.destinationCountry}
        value={values.destination}
        placeholder="City, address, or postal code"
        error={errors.destination}
        disabled={submitting}
        onCountryChange={(destinationCountry) =>
          onChange({ ...values, destinationCountry })
        }
        onValueChange={(destination) => onChange({ ...values, destination })}
      />
      </fieldset>

      <fieldset className="form-section" disabled={submitting}>
        <legend className="section-legend">Timing &amp; load</legend>
      <label>
        Departure
        <input
          name="departure"
          type="datetime-local"
          value={values.departureLocal}
          disabled={submitting}
          aria-invalid={Boolean(errors.departureLocal)}
          onChange={(event) =>
            onChange({ ...values, departureLocal: event.target.value })
          }
        />
        <span className="field-hint">Local time at the origin. Forecasts cover 14 days.</span>
        {errors.departureLocal ? (
          <span className="field-error">{errors.departureLocal}</span>
        ) : null}
      </label>

      <div className="form-row">
        <label>
          Gross weight (lb)
          <input
            name="load"
            inputMode="numeric"
            value={values.loadLb}
            disabled={submitting}
            aria-invalid={Boolean(errors.loadLb)}
            onChange={(event) => onChange({ ...values, loadLb: event.target.value })}
          />
          {errors.loadLb ? <span className="field-error">{errors.loadLb}</span> : null}
        </label>

        <label>
          Sample every
          <select
            name="interval"
            value={values.intervalMiles}
            disabled={submitting}
            onChange={(event) =>
              onChange({
                ...values,
                intervalMiles: Number(event.target.value) as 10 | 25 | 50,
              })
            }
          >
            <option value={10}>10 miles</option>
            <option value={25}>25 miles</option>
            <option value={50}>50 miles</option>
          </select>
        </label>
      </div>

      <div className="preset-row" role="group" aria-label="Load presets">
        {LOAD_PRESETS.map((preset) => (
          <button
            key={preset.lb}
            type="button"
            className={
              values.loadLb === preset.lb ? "preset-chip is-active" : "preset-chip"
            }
            disabled={submitting}
            onClick={() => onChange({ ...values, loadLb: preset.lb })}
          >
            {preset.label} lb
          </button>
        ))}
      </div>
      <p className="field-hint">
        Above 30,000 lb, 45–54 mph wind becomes No Travel. Above 40,000 lb, 35–44
        mph wind becomes Severe.
      </p>
      </fieldset>

      <button type="submit" disabled={!complete || disabled || submitting || blocked}>
        {submitting ? "Analyzing trip…" : "Analyze routes"}
      </button>
      {!complete && !submitting ? (
        <p className="submit-hint">Enter origin and destination (2+ characters each) to enable analyze.</p>
      ) : null}
      {blocked && blockedReason ? (
        <p className="submit-hint is-warn">{blockedReason}</p>
      ) : null}
    </form>
  );
}
