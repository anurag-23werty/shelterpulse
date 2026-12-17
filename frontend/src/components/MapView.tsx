import { useEffect, useRef } from "react";
import maplibregl from "maplibre-gl";
import type { Report, Shelter } from "../types";

const STYLE = {
  version: 8,
  sources: { osm: { type: "raster", tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"], tileSize: 256,
                    attribution: "(c) OpenStreetMap contributors" } },
  layers: [{ id: "osm", type: "raster", source: "osm", paint: { "raster-brightness-max": 0.45 } }],
} as any;

function colour(s: Shelter) {
  const f = s.forecast?.p10 ?? 0;
  return f >= 5 ? "#2ecc71" : f >= 1 ? "#f39c12" : "#e74c3c";
}

export default function MapView({ shelters, reports }: { shelters: Shelter[]; reports: Report[] }) {
  const el = useRef<HTMLDivElement>(null);
  const map = useRef<maplibregl.Map>();
  const markers = useRef<maplibregl.Marker[]>([]);

  useEffect(() => {
    map.current = new maplibregl.Map({ container: el.current!, style: STYLE, center: [77.22, 28.63], zoom: 11 });
    return () => map.current?.remove();
  }, []);

  useEffect(() => {
    markers.current.forEach((m) => m.remove());
    markers.current = [];
    shelters.forEach((s) => {
      const d = document.createElement("div");
      d.className = "shelter-dot";
      d.style.background = colour(s);
      d.style.opacity = s.stale_hours > 6 ? "0.4" : "1";
      d.title = `${s.shelter_code} ${s.name}: ${s.forecast.p10}-${s.forecast.p90} free (${s.purpose})`;
      markers.current.push(new maplibregl.Marker({ element: d }).setLngLat([s.lon, s.lat]).addTo(map.current!));
    });
    reports.forEach((r) => {
      const d = document.createElement("div");
      d.className = "report-pin";
      const size = 10 + r.score / 6;
      d.style.width = d.style.height = `${size}px`;
      d.title = r.explanation ?? `${r.score}`;
      markers.current.push(new maplibregl.Marker({ element: d }).setLngLat([r.lon, r.lat]).addTo(map.current!));
    });
  }, [shelters, reports]);

  return <div ref={el} className="map" />;
}
