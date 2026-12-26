export default function AppFooter() {
  return (
    <footer className="app-footer">
      <p>
        Plan a trip, compare the returned driving routes, then inspect the mile
        where weather is worst. Galehaul never invents a third route.
      </p>
      <p>
        Galehaul is a planning aid. It scores Mapbox driving routes with Open-Meteo
        forecasts at checkpoint arrival time. It does not replace official road
        closures, HGV restrictions, or a dispatcher’s judgment.
      </p>
      <p>
        Units: miles, mph, inches/hour, pounds. Load upgrades use strict
        greater-than: 30,000 lb and 40,000 lb do not trigger the next wind band.
        Forecasts cover 14 days. Departure is origin-local time.
      </p>
      <p>
        <a href="https://open-meteo.com/" target="_blank" rel="noreferrer">
          Weather data by Open-Meteo.com
        </a>
        {" · "}
        Routing and geocoding by Mapbox
        {" · "}
        <a
          href="https://www.openstreetmap.org/copyright"
          target="_blank"
          rel="noreferrer"
        >
          © OpenStreetMap contributors
        </a>
        {" · "}
        <a href="https://openfreemap.org/" target="_blank" rel="noreferrer">
          OpenFreeMap
        </a>
        {" · "}
        <a href="https://openmaptiles.org/" target="_blank" rel="noreferrer">
          OpenMapTiles
        </a>
      </p>
    </footer>
  );
}
