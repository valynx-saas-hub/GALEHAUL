import { analysisWeatherPeaks, forecastAccuracyNote } from "../weatherSummary";
import { formatNumber } from "../format";
import type { AnalyzeResponse } from "../types/trip";

type ForecastNoteProps = {
  analysis: AnalyzeResponse;
};

export default function ForecastNote({ analysis }: ForecastNoteProps) {
  const peaks = analysisWeatherPeaks(analysis);

  return (
    <section className="forecast-note" aria-label="Forecast source and peaks">
      <p>{forecastAccuracyNote(analysis)}</p>
      {peaks.sampled > 0 ? (
        <dl className="forecast-peaks">
          <div>
            <dt>Peak wind</dt>
            <dd>{formatNumber(peaks.wind_mph, 1, "mph")}</dd>
          </div>
          <div>
            <dt>Peak gust</dt>
            <dd>{formatNumber(peaks.gust_mph, 1, "mph")}</dd>
          </div>
          <div>
            <dt>Peak rain</dt>
            <dd>{formatNumber(peaks.rain_in_per_hr, 2, "in/hr")}</dd>
          </div>
          <div>
            <dt>Peak snow</dt>
            <dd>{formatNumber(peaks.snow_in_per_hr, 2, "in/hr")}</dd>
          </div>
        </dl>
      ) : null}
    </section>
  );
}