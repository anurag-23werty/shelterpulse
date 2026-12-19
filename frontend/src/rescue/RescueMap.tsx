import { useEffect, useRef } from "react";
import maplibregl from "maplibre-gl";
import { STALE_HOURS, type Report, type Shelter } from "./types";

export default function RescueMap({ reports, shelters }: { reports: Report[]; shelters: Shelter[] }) {
  const container = useRef<HTMLDivElement>(null);
  const map = useRef<maplibregl.Map | null>(null);
  useEffect(() => {
    if (!container.current) return;
    const instance = new maplibregl.Map({
      container: container.current,
      center: [77.22, 28.64],
      zoom: 11,
      style: {
        version: 8,
        sources: { streets: { type: "raster", tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"], tileSize: 256, attribution: "© OpenStreetMap contributors" } },
        layers: [{ id: "streets", type: "raster", source: "streets" }],
      },
    });
    instance.addControl(new maplibregl.NavigationControl({ showCompass: false }));
    map.current = instance;
    return () => { instance.remove(); map.current = null; };
  }, []);
  useEffect(() => {
    const instance = map.current;
    if (!instance) return;
    const markers = [
      ...reports.map(report => ({ lat: report.lat, lon: report.lon, title: report.report_id, color: report.critical ? "#C94B48" : "#E7A23B" })),
      ...shelters.map(shelter => ({
        lat: shelter.lat, lon: shelter.lon, title: shelter.name,
        color: shelter.stale_hours > STALE_HOURS || !shelter.forecast ? "#64748B" : shelter.forecast.p10 >= 5 ? "#167D72" : shelter.forecast.p10 > 0 ? "#E7A23B" : "#172B43",
      })),
    ].filter(marker => Number.isFinite(marker.lat) && Number.isFinite(marker.lon))
      .map(marker => {
        const pin = new maplibregl.Marker({ color: marker.color })
          .setLngLat([marker.lon, marker.lat]).addTo(instance);
        pin.getElement().setAttribute("aria-label", marker.title);
        pin.getElement().title = marker.title;
        return pin;
      });
    return () => markers.forEach(marker => marker.remove());
  }, [reports, shelters]);
  return <div ref={container} className="rescue-map" aria-label="Map of rescue cases and shelters" />;
}
