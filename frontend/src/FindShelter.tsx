import { lazy, Suspense, useCallback, useEffect, useState } from "react";
import { Badge, Button, Notice } from "./components/ui/primitives";
import { findNightShelters } from "./api";
import type { NightSearch, NightShelter, Who } from "./types";

const ShelterMap = lazy(() => import("./ShelterMap"));
const CENTRAL_DELHI = { lat: 28.6429, lon: 77.2195 };
const groups: [Who, string][] = [["general", "Anyone"], ["women", "Women only"], ["family", "Family with children"], ["children", "Child alone"]];
const purposes: Record<string, string> = { general: "Open to all", women: "Women", family: "Families", children: "Children", other: "Special purpose" };
const time = (iso: string) => new Date(iso).toLocaleString("en-IN", { timeZone: "Asia/Kolkata", day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
const beds = (s: NightShelter) => s.bedsExpected === null ? "No recent report" : s.bedsExpected === 0 ? "Likely full" : s.bedsLikely === s.bedsExpected ? `About ${s.bedsExpected} beds` : `${s.bedsLikely}–${s.bedsExpected} beds`;
const directions = (s: NightShelter) => `https://www.google.com/maps/dir/?api=1&destination=${s.lat},${s.lon}`;
const nearDelhi = (lat: number, lon: number) => Math.abs(lat - CENTRAL_DELHI.lat) < 0.6 && Math.abs(lon - CENTRAL_DELHI.lon) < 0.6;

export default function FindShelter() {
  const [people, setPeople] = useState(1);
  const [who, setWho] = useState<Who>("general");
  const [place, setPlace] = useState({ ...CENTRAL_DELHI, mine: false });
  const [placeNote, setPlaceNote] = useState("");
  const [result, setResult] = useState<NightSearch | null>(null);
  const [error, setError] = useState(false);
  const [answered, setAnswered] = useState("");   // the search the current result belongs to
  const search = [people, who, place.lat, place.lon].join();
  const [selected, setSelected] = useState("");

  useEffect(() => {
    let current = true;
    setError(false);
    const load = () => findNightShelters({ people, who, lat: place.lat, lon: place.lon })
      .then(r => { if (current) { setResult(r); setAnswered(search); setError(false); } })
      .catch(() => { if (current) setError(true); });
    const wait = setTimeout(() => void load(), 250);
    const timer = setInterval(() => void load(), 5 * 60000);
    return () => { current = false; clearTimeout(wait); clearInterval(timer); };
  }, [people, who, place]);

  const locate = () => {
    if (!navigator.geolocation) { setPlaceNote("This browser cannot share your location. Searching from central Delhi."); return; }
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        if (nearDelhi(coords.latitude, coords.longitude)) { setPlace({ lat: coords.latitude, lon: coords.longitude, mine: true }); setPlaceNote(""); }
        else setPlaceNote("You are outside Delhi, so we are searching from central Delhi.");
      },
      () => setPlaceNote("We could not get your location. Searching from central Delhi."));
  };
  const choose = useCallback((code: string) => setSelected(code), []);
  const byCode = new Map(result?.shelters.map(s => [s.code, s]));
  const chosen = byCode.get(selected);
  const fresh = answered === search;
  const searching = !fresh && !error;
  const matches = fresh ? result?.matches ?? [] : [];

  return <main className="grid">
    <section className="panel">
      <h1>Find a night shelter</h1>
      <p>Real Delhi government night shelters, with the beds we expect to be free.</p>
      <div className="form-row">
        <label>People<input type="number" min="1" max="50" value={people} onChange={e => setPeople(Math.min(50, Math.max(1, Math.round(Number(e.target.value)) || 1)))} /></label>
        <Button onClick={locate} variant="outline">Use my location</Button>
      </div>
      <label>Who needs shelter?<select value={who} onChange={e => setWho(e.target.value as Who)}>{groups.map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
      <p className="search-from" role="status">{placeNote || (place.mine ? "Searching from your location." : "Searching from central Delhi.")}</p>
      {who === "children" && <Notice tone="warning">For a child alone, call Childline on <a href="tel:1098">1098</a> first. It is free, day and night.</Notice>}
      {error && <Notice tone="warning" role="alert">We could not {fresh ? "refresh the shelter list. The one below may be out of date." : "load the shelter list. Please try again in a minute."} In an emergency call <a href="tel:112">112</a>.</Notice>}
      <h2>Nearest shelters {fresh && <span className="count">{matches.length}</span>}</h2>
      {searching && <p role="status">Searching…</p>}
      {result?.night && <p className="forecast-for">Bed forecast for the night of {new Date(result.night + "T00:00:00Z").toLocaleDateString("en-IN", { timeZone: "UTC", day: "numeric", month: "long" })}{result.updatedAt && `, updated ${time(result.updatedAt)}`}.</p>}
      {fresh && matches.length === 0 && <p className="empty">{who === "children" ? "We cannot confirm a free bed in a children's shelter. Call 1098 for help." : "No suitable shelter with enough expected beds. Try a smaller group, or call 112 in an emergency."}</p>}
      {matches.map(m => {
        const s = byCode.get(m.code);
        return s && <div key={s.code}><button type="button" aria-pressed={selected === s.code} className={`card ${selected === s.code ? "chosen" : ""}`} onClick={() => choose(s.code)}>
          <span className="card-top"><b>{s.name}</b><strong>{beds(s)}</strong></span>
          <span className="card-distance">{s.approximate && "About "}{m.distanceKm} km away in a straight line</span>
          <span className="tags"><Badge tone={m.likely ? "success" : "warning"}>{m.likely ? "Beds likely" : s.old ? "Old report, less certain" : "May be full"}</Badge><span>{purposes[s.purpose] ?? s.purpose}</span></span>
          {s.reportedAt && <small>Shelter last reported {time(s.reportedAt)}</small>}
        </button>{selected === s.code && <a className="card-link" href={directions(s)} target="_blank" rel="noreferrer">Get directions{s.approximate && " (approximate location)"}</a>}</div>;
      })}
      {result && <small className="source">Source: occupancy reports published by the Delhi Urban Shelter Improvement Board (DUSIB). Beds are our forecast, not a booking. {result.withoutLocation > 0 && `${result.withoutLocation} shelters have no published location and are not shown.`}</small>}
    </section>
    <section className="map-panel">
      <Suspense fallback={<div className="map" role="status">Loading map…</div>}><ShelterMap shelters={result?.shelters ?? []} from={place} people={people} selected={selected} onSelect={choose} /></Suspense>
      {chosen
        ? <div className="map-caption"><b>{chosen.name}</b><span>{beds(chosen)}{chosen.capacity ? ` · ${chosen.capacity} places in total` : ""} · {purposes[chosen.purpose] ?? chosen.purpose}</span>{chosen.approximate && <span>The pin is approximate. Ask locally for the exact spot.</span>}<a href={directions(chosen)} target="_blank" rel="noreferrer">Get directions</a></div>
        : <div className="map-caption map-key"><span><i className="dot open" />Enough beds expected</span><span><i className="dot full" />Not enough beds expected</span><span><i className="dot closed" />No recent report</span></div>}
    </section>
  </main>;
}
