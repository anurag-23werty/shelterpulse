import { useEffect, useRef } from "react";
import maplibregl from "maplibre-gl";
import type { NightShelter } from "./types";

type Props = { shelters: NightShelter[]; from: { lat: number; lon: number }; people: number; selected: string; onSelect: (code: string) => void };

export default function ShelterMap({ shelters, from, people, selected, onSelect }: Props) {
  const node = useRef<HTMLDivElement>(null);
  const map = useRef<maplibregl.Map | null>(null);
  const pins = useRef(new Map<string, HTMLElement>());

  useEffect(() => {
    if (!node.current) return;
    const instance = new maplibregl.Map({ container: node.current, center: [from.lon, from.lat], zoom: 12, style: { version: 8, sources: { osm: { type: "raster", tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"], tileSize: 256, attribution: "© OpenStreetMap contributors" } }, layers: [{ id: "osm", source: "osm", type: "raster" }] } });
    instance.addControl(new maplibregl.NavigationControl({ showCompass: false }));
    map.current = instance;
    return () => { instance.remove(); map.current = null; };
  }, []);

  useEffect(() => { map.current?.easeTo({ center: [from.lon, from.lat] }); }, [from]);

  useEffect(() => {
    const instance = map.current;
    if (!instance) return;
    const markers = shelters.map(s => {
      const state = s.bedsExpected === null ? "closed" : s.bedsExpected >= people ? "open" : "full";
      const pin = document.createElement("button");
      pin.type = "button";
      pin.className = `map-pin ${state}`;
      pin.title = `${s.name}, ${state === "closed" ? "no recent report" : state === "open" ? `about ${s.bedsExpected} beds expected` : "not enough beds expected"}`;
      pin.setAttribute("aria-label", pin.title);
      pin.onclick = () => onSelect(s.code);
      pins.current.set(s.code, pin);
      return new maplibregl.Marker({ element: pin }).setLngLat([s.lon, s.lat]).addTo(instance);
    });
    return () => { markers.forEach(m => m.remove()); pins.current.clear(); };
  }, [shelters, people, onSelect]);

  useEffect(() => {
    pins.current.forEach((pin, code) => { pin.classList.toggle("selected", code === selected); pin.setAttribute("aria-pressed", String(code === selected)); });
  }, [selected, shelters, people]);

  useEffect(() => {
    const s = shelters.find(item => item.code === selected);
    if (s) map.current?.easeTo({ center: [s.lon, s.lat] });
  }, [selected]);

  return <div ref={node} className="map" role="region" aria-label="Map of Delhi night shelters" />;
}
