import { useEffect, useState } from "react";
import maplibregl from "maplibre-gl";
import type { Shelter } from "./types";

export default function ShelterMap({ shelters, selected, onSelect }: { shelters: Shelter[]; selected?: string; onSelect: (id: string) => void }) {
  const [node, setNode] = useState<HTMLDivElement | null>(null);
  useEffect(() => {
    if (!node) return;
    const map = new maplibregl.Map({ container: node, center: [72.8777, 19.076], zoom: 11, style: { version: 8, sources: { osm: { type: "raster", tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"], tileSize: 256, attribution: "© OpenStreetMap contributors" } }, layers: [{ id: "osm", source: "osm", type: "raster" }] } as maplibregl.StyleSpecification });
    const markers = shelters.map(s => {
      const pin = document.createElement("button"); pin.className = `map-pin ${s.status === "OPEN" ? "open" : "closed"} ${s.shelterId === selected ? "selected" : ""}`; pin.setAttribute("aria-pressed", String(s.shelterId === selected)); pin.title = `${s.name}, ${s.availableCapacity} spaces, ${s.status}`; pin.setAttribute("aria-label", pin.title); pin.onclick = () => onSelect(s.shelterId);
      return new maplibregl.Marker({ element: pin }).setLngLat([s.longitude, s.latitude]).addTo(map);
    });
    return () => { markers.forEach(m => m.remove()); map.remove(); };
  }, [node, shelters, selected, onSelect]);
  return <div ref={setNode} className="map" role="region" aria-label="Shelter map" />;
}

