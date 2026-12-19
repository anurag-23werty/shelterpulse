import { useEffect, useRef, useState } from "react";
import maplibregl from "maplibre-gl";
import { Button } from "../components/ui/primitives";

export type Point = { lat: number; lon: number };
const areas: [string, number, number][] = [
  ["AIIMS", 28.5672, 77.21], ["Anand Vihar", 28.6469, 77.316], ["Connaught Place", 28.6315, 77.2167], ["Dwarka", 28.5921, 77.046],
  ["Hazrat Nizamuddin", 28.5886, 77.2534], ["Karol Bagh", 28.6514, 77.1907], ["Kashmere Gate", 28.6675, 77.228], ["New Delhi Railway Station", 28.6429, 77.2195],
  ["Old Delhi Railway Station", 28.661, 77.2275], ["Okhla", 28.5355, 77.275], ["Rohini", 28.7383, 77.0822], ["Shahdara", 28.6735, 77.2893],
];

export default function LocationPicker({ value, onChange }: { value: Point | null; onChange: (point: Point) => void }) {
  const node = useRef<HTMLDivElement>(null);
  const map = useRef<maplibregl.Map | null>(null);
  const pick = useRef(onChange);
  pick.current = onChange;
  const [note, setNote] = useState("");

  useEffect(() => {
    if (!node.current) return;
    const instance = new maplibregl.Map({ container: node.current, center: [77.2195, 28.6429], zoom: 11, style: { version: 8, sources: { osm: { type: "raster", tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"], tileSize: 256, attribution: "© OpenStreetMap contributors" } }, layers: [{ id: "osm", type: "raster", source: "osm" }] } });
    instance.addControl(new maplibregl.NavigationControl({ showCompass: false }));
    instance.on("click", event => pick.current({ lat: event.lngLat.lat, lon: event.lngLat.lng }));
    map.current = instance;
    return () => { instance.remove(); map.current = null; };
  }, []);

  useEffect(() => {
    if (!map.current || !value) return;
    const marker = new maplibregl.Marker({ color: "#C94B48" }).setLngLat([value.lon, value.lat]).addTo(map.current);
    return () => { marker.remove(); };
  }, [value]);

  const pinCentre = () => { const c = map.current?.getCenter(); if (c) onChange({ lat: c.lat, lon: c.lng }); };
  const locate = () => navigator.geolocation?.getCurrentPosition(
    ({ coords }) => { setNote(""); onChange({ lat: coords.latitude, lon: coords.longitude }); map.current?.jumpTo({ center: [coords.longitude, coords.latitude], zoom: 15 }); },
    () => setNote("Could not get your location. Tap the map instead."));

  return <fieldset className="call-location"><legend>Where are they?</legend>
    <label>Go to an area<select defaultValue="" onChange={event => { const area = areas.find(([name]) => name === event.target.value); if (area) map.current?.jumpTo({ center: [area[2], area[1]], zoom: 14 }); }}>
      <option value="" disabled>Choose an area</option>{areas.map(([name]) => <option key={name}>{name}</option>)}</select></label>
    <p>Then tap the exact spot on the map.</p>
    <div ref={node} className="call-map" role="region" aria-label="Choose the location on the map" />
    <div className="field-actions"><Button variant="outline" onClick={pinCentre}>Pin the map centre</Button><Button variant="outline" onClick={locate}>I am there now</Button></div>
    <p role="status">{note || (value ? `Location set: ${value.lat.toFixed(4)}, ${value.lon.toFixed(4)}` : "No location set yet.")}</p>
  </fieldset>;
}
