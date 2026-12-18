import { useEffect, useState } from "react";
import { signIn, signOut } from "aws-amplify/auth";
import maplibregl from "maplibre-gl";
import { api, cachedAt, mockMode, usingCachedData } from "./api";
import type { Alert, Needs, Recommendation, Shelter } from "./types";

const labels: Record<string, string> = { medicalAid: "Medical aid", wheelchairAccessible: "Wheelchair access", drinkingWater: "Drinking water", sanitation: "Sanitation", foodServings: "Food servings", waterLitres: "Water litres", blankets: "Blankets" };
const startNeeds: Needs = { familySize: 4, latitude: 19.076, longitude: 72.8777, requiredFacilities: ["wheelchairAccessible"] };
type Tab = "find" | "operator" | "ngo";

function ShelterMap({ shelters, selected, onSelect }: { shelters: Shelter[]; selected?: string; onSelect: (id: string) => void }) {
  const [node, setNode] = useState<HTMLDivElement | null>(null);
  useEffect(() => {
    if (!node) return;
    const map = new maplibregl.Map({ container: node, center: [72.8777, 19.076], zoom: 11, style: { version: 8, sources: { osm: { type: "raster", tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"], tileSize: 256, attribution: "© OpenStreetMap contributors" } }, layers: [{ id: "osm", source: "osm", type: "raster" }] } as maplibregl.StyleSpecification });
    const markers = shelters.map(s => {
      const pin = document.createElement("button"); pin.className = `map-pin ${s.status === "OPEN" ? "open" : "closed"} ${s.shelterId === selected ? "selected" : ""}`; pin.title = `${s.name}, ${s.availableCapacity} spaces, ${s.status}`; pin.setAttribute("aria-label", pin.title); pin.onclick = () => onSelect(s.shelterId);
      return new maplibregl.Marker({ element: pin }).setLngLat([s.longitude, s.latitude]).addTo(map);
    });
    return () => { markers.forEach(m => m.remove()); map.remove(); };
  }, [node, shelters, selected, onSelect]);
  return <div ref={setNode} className="map" role="region" aria-label="Shelter map" />;
}

export default function App() {
  const [tab, setTab] = useState<Tab>("find");
  const [shelters, setShelters] = useState<Shelter[]>([]);
  const [needs, setNeeds] = useState<Needs>(startNeeds);
  const [matches, setMatches] = useState<Recommendation[]>([]);
  const [selected, setSelected] = useState("SH001");
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [analytics, setAnalytics] = useState({ shelters: 0, open: 0, availableSpaces: 0, alerts: 0 });
  const [summary, setSummary] = useState("");
  const [message, setMessage] = useState("");
  const [cached, setCached] = useState(false);
  const [login, setLogin] = useState({ username: "", password: "" });
  const [signedIn, setSignedIn] = useState(mockMode);
  const [edit, setEdit] = useState({ occupied: 0, status: "OPEN" as Shelter["status"], foodServings: 0, waterLitres: 0, blankets: 0 });
  const current = shelters.find(s => s.shelterId === selected);

  const refresh = async () => {
    try {
      const next = await api.shelters(); setShelters(next);
      setMatches(await api.recommend(needs));
      setCached(usingCachedData);
      if (tab === "ngo") { setAlerts(await api.alerts()); setAnalytics(await api.analytics()); }
      setMessage("");
    } catch (e) { setMessage(String(e)); }
  };
  useEffect(() => { void refresh(); const timer = setInterval(() => void refresh(), 10000); return () => clearInterval(timer); }, [tab, needs]);
  useEffect(() => { if (current) setEdit({ occupied: current.occupied, status: current.status, ...current.resources }); }, [selected, current?.version]);
  const choose = (id: string) => setSelected(id);
  const setFacility = (key: string) => setNeeds(v => ({ ...v, requiredFacilities: v.requiredFacilities.includes(key) ? v.requiredFacilities.filter(x => x !== key) : [...v.requiredFacilities, key] }));
  const loginNow = async () => { try { await signIn(login); setSignedIn(true); setMessage(""); } catch (e) { setMessage(String(e)); } };
  const save = async () => { if (!current) return; try { let updated = await api.update(current.shelterId, current.version, { occupied: edit.occupied, status: edit.status }); updated = await api.resources(current.shelterId, updated.version, { foodServings: edit.foodServings, waterLitres: edit.waterLitres, blankets: edit.blankets }); setMessage(`${updated.name} updated. Citizen recommendations will refresh.`); await refresh(); } catch (e) { setMessage(String(e)); } };
  const useLocation = () => navigator.geolocation?.getCurrentPosition(p => setNeeds(v => ({ ...v, latitude: p.coords.latitude, longitude: p.coords.longitude })), () => setMessage("Location unavailable. Using demo location."));

  return <div className="app">
    <header className="top"><div><div className="brand">REFUAR <span>●</span></div><small>Find Refuge. Find Safety.</small></div><nav aria-label="Main navigation"><button className={tab === "find" ? "active" : ""} onClick={() => setTab("find")}>Find shelter</button><button className={tab === "operator" ? "active" : ""} onClick={() => setTab("operator")}>Operator</button><button className={tab === "ngo" ? "active" : ""} onClick={() => setTab("ngo")}>NGO dashboard</button></nav></header>
    <div className="banner"><b>Prototype with simulated shelter data.</b> Confirm availability and travel safety with local authorities before moving. {mockMode ? <span>Demo mode · changes stay in this browser</span> : cached && <span>Cached data from {cachedAt() ? new Date(cachedAt()!).toLocaleString() : "unknown time"} · may be outdated</span>}</div>
    {message && <div className="notice" role="status">{message}</div>}
    {tab === "find" && <main className="grid"><section className="panel"><h1>Find a safe place nearby</h1><p>See available spaces and facilities, then find shelters that fit your group.</p><div className="form-row"><label>People in your group<input type="number" min="1" max="50" value={needs.familySize} onChange={e => setNeeds(v => ({ ...v, familySize: Math.max(1, Number(e.target.value)) }))} /></label><button onClick={useLocation} className="secondary">Use my location</button></div><fieldset><legend>Facilities you need</legend>{Object.entries(labels).slice(0, 4).map(([key, label]) => <label className="check" key={key}><input type="checkbox" checked={needs.requiredFacilities.includes(key)} onChange={() => setFacility(key)} /> {label}</label>)}</fieldset><button onClick={() => void refresh()}>Find suitable shelters</button><h2>Recommended shelters <span className="count">{matches.length}</span></h2>{matches.length === 0 && <p className="empty">No eligible shelters found. Contact local emergency services for help.</p>}{matches.map((m, i) => <article className={`card ${selected === m.shelter.shelterId ? "chosen" : ""}`} key={m.shelter.shelterId} onClick={() => choose(m.shelter.shelterId)}><div className="card-top"><b>{i + 1}. {m.shelter.name}</b><strong>{m.score}</strong></div><p>{m.distanceKm} km away · {m.shelter.availableCapacity} spaces</p><div className="tags"><span className="good">Open</span>{m.shelter.facilities.wheelchairAccessible && <span>Wheelchair access</span>}{m.shelter.stale && <span className="warning">Update is old</span>}</div><small>Updated {new Date(m.shelter.lastUpdated).toLocaleString()} · Straight-line distance</small></article>)}</section><section className="map-panel"><ShelterMap shelters={shelters} selected={selected} onSelect={choose} />{current && <div className="map-caption"><b>{current.name}</b><span>{current.status} · {current.availableCapacity} spaces · {current.stale ? "Stale update" : "Recently updated"}</span></div>}</section></main>}
    {tab !== "find" && !signedIn && <main className="auth panel"><h1>Team sign in</h1><p>Operator and NGO access requires a Cognito account.</p><label>Email<input value={login.username} onChange={e => setLogin(v => ({ ...v, username: e.target.value }))} /></label><label>Password<input type="password" value={login.password} onChange={e => setLogin(v => ({ ...v, password: e.target.value }))} /></label><button onClick={() => void loginNow()}>Sign in</button></main>}
    {tab === "operator" && signedIn && <main className="ops"><div className="section-title"><div><h1>Shelter operations</h1><p>Update capacity and supplies as conditions change.</p></div>{!mockMode && <button className="secondary" onClick={() => { void signOut(); setSignedIn(false); }}>Sign out</button>}</div><div className="ops-grid"><section className="panel"><label>Choose shelter<select value={selected} onChange={e => choose(e.target.value)}>{shelters.map(s => <option key={s.shelterId} value={s.shelterId}>{s.name}</option>)}</select></label>{current && <><p>{current.availableCapacity} of {current.totalCapacity} spaces available</p><label>Current occupants<input type="number" min="0" max={current.totalCapacity} value={edit.occupied} onChange={e => setEdit(v => ({ ...v, occupied: Number(e.target.value) }))} /></label><label>Status<select value={edit.status} onChange={e => setEdit(v => ({ ...v, status: e.target.value as Shelter["status"] }))}><option>OPEN</option><option>FULL</option><option>CLOSED</option></select></label><h2>Supplies</h2>{(["foodServings", "waterLitres", "blankets"] as const).map(k => <label key={k}>{labels[k]}<input type="number" min="0" value={edit[k]} onChange={e => setEdit(v => ({ ...v, [k]: Number(e.target.value) }))} /></label>)}<button onClick={() => void save()}>Save shelter update</button></>}</section><section className="panel"><h2>All shelters</h2>{shelters.map(s => <div className="list-row" key={s.shelterId} onClick={() => choose(s.shelterId)}><b>{s.name}</b><span>{s.status} · {s.availableCapacity} spaces</span></div>)}</section></div></main>}
    {tab === "ngo" && signedIn && <main className="ops"><div className="section-title"><div><h1>Relief command</h1><p>Monitor space and supply shortages across shelters.</p></div><button className="secondary" onClick={() => void refresh()}>Refresh</button></div><div className="metrics"><div><strong>{analytics.open}</strong><span>Open shelters</span></div><div><strong>{analytics.availableSpaces}</strong><span>Available spaces</span></div><div><strong>{analytics.alerts}</strong><span>Supply alerts</span></div></div><div className="ops-grid"><section className="panel"><h2>Resource shortages</h2>{alerts.length === 0 && <p>No shortages detected.</p>}{alerts.map((a, i) => <article className="alert" key={`${a.shelterId}-${a.resource}-${i}`}><span className={a.severity === "CRITICAL" ? "critical" : "warning"}>{a.severity}</span><b>{a.shelterName}</b><p>{labels[a.resource]}: {a.current} available, {a.deficit} below threshold</p></article>)}</section><section className="panel"><h2>Relief summary</h2><p>{summary || "Generate a summary from current structured alerts."}</p><button onClick={() => void api.summary().then(v => setSummary(v.text)).catch(e => setMessage(String(e)))}>Generate summary</button><small>AI only summarizes verified alert data. Matching uses fixed rules.</small></section></div></main>}
  </div>;
}
