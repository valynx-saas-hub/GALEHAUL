import { useEffect, useRef, useState } from "react";
import {
  Map,
  NavigationControl,
  setWorkerUrl,
  type GeoJSONSource,
} from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import "maplibre-gl/dist/maplibre-gl.css";
import {
  buildHeatmapCollection,
  heatmapCellRadiusPx,
} from "../map/heatmapLayer";
import {
  buildCheckpointCollection,
  buildSegmentCollection,
  routeBounds,
} from "../map/routeLayers";
import type {
  AnalyzeResponse,
  CheckpointSelection,
  HeatmapHour,
} from "../types/trip";

setWorkerUrl(workerUrl);

type MapViewProps = {
  analysis: AnalyzeResponse | null;
  selectedRouteId: string | null;
  selection: CheckpointSelection | null;
  heatmapHour: HeatmapHour | null;
  onSelectCheckpoint: (selection: CheckpointSelection) => void;
};

const EMPTY_COLLECTION = { type: "FeatureCollection" as const, features: [] };

export default function MapView({
  analysis,
  selectedRouteId,
  selection,
  heatmapHour,
  onSelectCheckpoint,
}: MapViewProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<Map | null>(null);
  const readyRef = useRef(false);
  const analysisRef = useRef(analysis);
  const selectedRef = useRef(selectedRouteId);
  const selectionRef = useRef(selection);
  const heatmapRef = useRef(heatmapHour);
  const onSelectRef = useRef(onSelectCheckpoint);
  const fittedIdRef = useRef<string | null>(null);
  const paintFrameRef = useRef<number | null>(null);
  const [mapError, setMapError] = useState<string | null>(null);

  useEffect(() => {
    analysisRef.current = analysis;
    selectedRef.current = selectedRouteId;
    selectionRef.current = selection;
    heatmapRef.current = heatmapHour;
    onSelectRef.current = onSelectCheckpoint;
  }, [analysis, selectedRouteId, selection, heatmapHour, onSelectCheckpoint]);

  useEffect(() => {
    const map = mapRef.current;
    const container = containerRef.current;
    if (!map || !container) {
      return;
    }
    const resize = () => {
      map.resize();
    };
    const observer = new ResizeObserver(resize);
    observer.observe(container);
    window.addEventListener("resize", resize);
    resize();
    return () => {
      observer.disconnect();
      window.removeEventListener("resize", resize);
    };
  }, [analysis]);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) {
      return;
    }

    const map = new Map({
      container: containerRef.current,
      style: "https://tiles.openfreemap.org/styles/liberty",
      center: [12, 22],
      zoom: 1.6,
      attributionControl: {
        compact: true,
        customAttribution: [
          "Routing and geocoding by Mapbox",
          "Weather data by Open-Meteo.com",
        ],
      },
    });
    map.addControl(new NavigationControl({ showCompass: false }), "top-right");
    mapRef.current = map;
    map.on("error", (event) => {
      const message = String(event.error?.message ?? event.error ?? "");
      if (/tile|ajax|failed to fetch|style|glyph|source/i.test(message)) {
        setMapError("Map tiles failed to load. Route results still appear in the planner.");
      }
    });

    map.on("load", () => {
      setMapError(null);
      map.addSource("heatmap-grid", {
        type: "geojson",
        data: EMPTY_COLLECTION,
      });
      map.addSource("route-segments", {
        type: "geojson",
        data: EMPTY_COLLECTION,
      });
      map.addSource("checkpoints", {
        type: "geojson",
        data: EMPTY_COLLECTION,
      });

      map.addLayer({
        id: "heatmap-grid",
        type: "circle",
        source: "heatmap-grid",
        paint: {
          "circle-color": ["get", "color"],
          "circle-radius": 12,
          "circle-opacity": 0.42,
          "circle-blur": 0.18,
        },
      });

      map.addLayer({
        id: "route-casing",
        type: "line",
        source: "route-segments",
        layout: { "line-join": "round", "line-cap": "round" },
        paint: {
          "line-color": "#241c14",
          "line-width": [
            "case",
            ["==", ["get", "selected"], 1],
            8,
            ["==", ["get", "recommended"], 1],
            7,
            4.5,
          ],
          "line-opacity": [
            "case",
            ["==", ["get", "selected"], 1],
            0.9,
            ["==", ["get", "recommended"], 1],
            0.55,
            0.25,
          ],
        },
      });

      map.addLayer({
        id: "route-segments",
        type: "line",
        source: "route-segments",
        layout: { "line-join": "round", "line-cap": "round" },
        paint: {
          "line-color": ["get", "color"],
          "line-width": [
            "case",
            ["==", ["get", "selected"], 1],
            5,
            ["==", ["get", "recommended"], 1],
            4.5,
            2.5,
          ],
          "line-opacity": [
            "case",
            ["==", ["get", "selected"], 1],
            1,
            0.72,
          ],
        },
      });

      map.addLayer({
        id: "checkpoints",
        type: "circle",
        source: "checkpoints",
        paint: {
          "circle-color": ["get", "color"],
          "circle-stroke-color": "#f4efe4",
          "circle-stroke-width": [
            "case",
            ["==", ["get", "inspected"], 1],
            3,
            1.5,
          ],
          "circle-radius": [
            "case",
            ["==", ["get", "inspected"], 1],
            8,
            ["==", ["get", "selected"], 1],
            6,
            4.5,
          ],
          "circle-opacity": [
            "case",
            ["==", ["get", "selected"], 1],
            1,
            0.7,
          ],
        },
      });

      map.on("click", "checkpoints", (event) => {
        const feature = event.features?.[0];
        if (!feature) {
          return;
        }
        const routeId = String(feature.properties?.routeId ?? "");
        const index = Number(feature.properties?.index);
        if (!routeId || Number.isNaN(index)) {
          return;
        }
        onSelectRef.current({ routeId, index });
      });
      map.on("mouseenter", "checkpoints", () => {
        map.getCanvas().style.cursor = "pointer";
      });
      map.on("mouseleave", "checkpoints", () => {
        map.getCanvas().style.cursor = "";
      });

      const refreshHeatmapPaint = () => {
        if (paintFrameRef.current !== null) {
          return;
        }
        paintFrameRef.current = window.requestAnimationFrame(() => {
          paintFrameRef.current = null;
          applyHeatmapLayer(map);
        });
      };
      map.on("zoom", refreshHeatmapPaint);
      map.on("moveend", refreshHeatmapPaint);

      readyRef.current = true;
      applyRouteLayers(map);
      applyHeatmapLayer(map);
    });

    const resize = () => map.resize();
    window.addEventListener("resize", resize);
    const observer = new ResizeObserver(resize);
    observer.observe(containerRef.current);

    return () => {
      window.removeEventListener("resize", resize);
      observer.disconnect();
      if (paintFrameRef.current !== null) {
        window.cancelAnimationFrame(paintFrameRef.current);
      }
      readyRef.current = false;
      map.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !readyRef.current) {
      return;
    }
    applyRouteLayers(map);
  }, [analysis, selectedRouteId, selection]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !readyRef.current) {
      return;
    }
    applyHeatmapLayer(map);
  }, [heatmapHour]);

  function applyHeatmapLayer(map: Map) {
    const heatmapSource = map.getSource("heatmap-grid") as GeoJSONSource | undefined;
    if (!heatmapSource) {
      return;
    }

    void heatmapSource.setData(buildHeatmapCollection(heatmapRef.current));
    if (map.getLayer("heatmap-grid")) {
      map.setPaintProperty(
        "heatmap-grid",
        "circle-radius",
        heatmapCellRadiusPx(
          (lonLat) => map.project(lonLat),
          heatmapRef.current,
        ),
      );
    }
  }

  function applyRouteLayers(map: Map) {
    const current = analysisRef.current;
    const selected = selectedRef.current;
    const segmentSource = map.getSource("route-segments") as GeoJSONSource | undefined;
    const checkpointSource = map.getSource("checkpoints") as GeoJSONSource | undefined;
    if (!segmentSource || !checkpointSource) {
      return;
    }

    if (!current || !selected) {
      void segmentSource.setData(EMPTY_COLLECTION);
      void checkpointSource.setData(EMPTY_COLLECTION);
      return;
    }

    void segmentSource.setData(buildSegmentCollection(current, selected));
    void checkpointSource.setData(
      buildCheckpointCollection(current, selected, selectionRef.current),
    );

    if (fittedIdRef.current !== current.request_id) {
      const bounds = routeBounds(current.routes);
      if (bounds) {
        const wide = window.innerWidth > 860;
        map.fitBounds(bounds, {
          padding: wide
            ? { top: 48, right: 36, bottom: 156, left: 36 }
            : { top: 36, right: 36, bottom: 188, left: 36 },
          duration: 600,
        });
      }
      fittedIdRef.current = current.request_id;
    }
  }

  return (
    <>
      <div ref={containerRef} className="map-canvas" />
      {!analysis ? (
        <div className="map-empty" aria-hidden="true">
          <p className="map-empty-title">Route map</p>
          <p className="map-empty-copy">
            Analyze a trip to draw up to three driving options with weather-colored checkpoints.
          </p>
        </div>
      ) : null}
      {mapError ? <p className="map-error">{mapError}</p> : null}
    </>
  );
}
