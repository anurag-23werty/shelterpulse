import { lazy, Suspense, useEffect, useState } from "react";
import { StaffGate, StaffLogin, StaffSignOut } from "./auth/StaffGate";
import { useStaff } from "./auth/staff";
import { Badge, Button, Notice } from "./components/ui/primitives";
import { api, cachedAt, mockMode, usingCachedData } from "./api";
import type { Alert, Needs, Recommendation, Shelter } from "./types";

const labels: Record<string, string> = { medicalAid: "Medical aid", wheelchairAccessible: "Wheelchair access", drinkingWater: "Drinking water", sanitation: "Sanitation", foodServings: "Food servings", waterLitres: "Water litres", blankets: "Blankets" };
const startNeeds: Needs = { familySize: 4, latitude: 19.076, longitude: 72.8777, requiredFacilities: ["wheelchairAccessible"] };
type Tab = "find" | "operator" | "ngo" | "staff";

const ShelterMap = lazy(() => import("./ShelterMap"));
const RescueWorkspace = lazy(() => import("./rescue/RescueWorkspace"));

export default function App() {
  const [rescueOpen, setRescueOpen] = useState(false);
  return rescueOpen
    ? <Suspense fallback={<p role="status">Loading rescue operations…</p>}><RescueWorkspace exit={() => setRescueOpen(false)} /></Suspense>
    : <ShelterServices openRescue={() => setRescueOpen(true)} />;
}

function ShelterServices({ openRescue }: { openRescue: () => void }) {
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
  const { session } = useStaff();
  const canOperate = mockMode || Boolean(session?.roles.includes("operator"));
  const canMonitor = mockMode || Boolean(session?.roles.includes("ngo"));
  const [assignedShelters, setAssignedShelters] = useState<Shelter[]>([]);
  const [edit, setEdit] = useState({ occupied: 0, status: "OPEN" as Shelter["status"], foodServings: 0, waterLitres: 0, blankets: 0 });
  const current = (tab === "operator" ? assignedShelters : shelters).find(s => s.shelterId === selected);

  const refresh = async () => {
    try {
      if (tab === "operator" && canOperate) {
        const own = await api.operatorShelters();
        setAssignedShelters(own);
        setSelected(previous => own.some(shelter => shelter.shelterId === previous) ? previous : own[0]?.shelterId ?? "");
        return;
      }
      if (tab === "ngo") {
        if (canMonitor) {
          const [nextAlerts, nextAnalytics] = await Promise.all([api.alerts(), api.analytics()]);
          setAlerts(nextAlerts);
          setAnalytics(nextAnalytics);
        }
        return;
      }
      if (tab !== "find") return;
      const next = await api.shelters(); setShelters(next);
      setMatches(await api.recommend(needs));
      setCached(usingCachedData);
      setMessage("");
    } catch (e) { setMessage(String(e)); }
  };
  useEffect(() => { void refresh(); const timer = setInterval(() => void refresh(), 10000); return () => clearInterval(timer); }, [tab, needs, canOperate, canMonitor, session?.subject]);
  useEffect(() => { if (current) setEdit({ occupied: current.occupied, status: current.status, ...current.resources }); }, [selected, current?.version]);
  const choose = (id: string) => setSelected(id);
  const setFacility = (key: string) => setNeeds(v => ({ ...v, requiredFacilities: v.requiredFacilities.includes(key) ? v.requiredFacilities.filter(x => x !== key) : [...v.requiredFacilities, key] }));
  const save = async () => { if (!current) return; try { let updated = await api.update(current.shelterId, current.version, { occupied: edit.occupied, status: edit.status }); updated = await api.resources(current.shelterId, updated.version, { foodServings: edit.foodServings, waterLitres: edit.waterLitres, blankets: edit.blankets }); setMessage(`${updated.name} updated. Citizen recommendations will refresh.`); await refresh(); } catch (e) { setMessage(String(e)); } };
  const useLocation = () => navigator.geolocation?.getCurrentPosition(p => setNeeds(v => ({ ...v, latitude: p.coords.latitude, longitude: p.coords.longitude })), () => setMessage("Location unavailable. Using demo location."));

  return <div className="app">
    <header className="top"><div><div className="brand"><span className="brand-mark" aria-hidden="true">⌂</span><div>REFUAR<small>Shelter coordination</small></div></div></div><nav aria-label="Main navigation"><button className={tab === "find" ? "active" : ""} aria-pressed={tab === "find"} onClick={() => setTab("find")}>Find shelter</button><button className={tab === "operator" ? "active" : ""} aria-pressed={tab === "operator"} onClick={() => setTab("operator")}>Operator</button><button className={tab === "ngo" ? "active" : ""} aria-pressed={tab === "ngo"} onClick={() => setTab("ngo")}>NGO dashboard</button><button onClick={openRescue}>Rescue operations</button><button className="staff-nav" aria-current={tab === "staff" ? "page" : undefined} onClick={() => setTab("staff")}>{session ? "Staff account" : "Staff sign in"}</button></nav></header>
    <Notice className="banner" tone="warning"><b>Prototype with simulated shelter data.</b> Confirm availability and travel safety with local authorities before moving. {mockMode ? <span>Demo mode · changes stay in this browser</span> : cached && <span>Cached data from {cachedAt() ? new Date(cachedAt()!).toLocaleString() : "unknown time"} · may be outdated</span>}</Notice>
    {message && <Notice className="notice" role="status">{message}</Notice>}
    {tab === "find" && <main className="grid"><section className="panel"><h1>Find a shelter</h1><p>See available spaces and facilities, then find shelters that fit your group.</p><div className="form-row"><label>People in your group<input type="number" min="1" max="50" value={needs.familySize} onChange={e => setNeeds(v => ({ ...v, familySize: Math.max(1, Number(e.target.value)) }))} /></label><Button onClick={useLocation} variant="outline">Use my location</Button></div><fieldset><legend>Facilities you need</legend>{Object.entries(labels).slice(0, 4).map(([key, label]) => <label className="check" key={key}><input type="checkbox" checked={needs.requiredFacilities.includes(key)} onChange={() => setFacility(key)} /> {label}</label>)}</fieldset><button className="find-action" onClick={() => void refresh()}>Find suitable shelters</button><h2>Recommended shelters <span className="count">{matches.length}</span></h2>{matches.length === 0 && <p className="empty">No eligible shelters found. Contact local emergency services for help.</p>}{matches.map(m => <button type="button" aria-pressed={selected === m.shelter.shelterId} className={`card ${selected === m.shelter.shelterId ? "chosen" : ""}`} key={m.shelter.shelterId} onClick={() => choose(m.shelter.shelterId)}><span className="card-top"><b>{m.shelter.name}</b><strong>{m.shelter.availableCapacity} spaces</strong></span><span className="card-distance">{m.distanceKm} km away</span><span className="tags"><Badge tone="success">Open</Badge>{m.shelter.facilities.wheelchairAccessible && <span>Wheelchair access</span>}{m.shelter.stale && <Badge tone="warning">Update is old</Badge>}</span><small>Updated {new Date(m.shelter.lastUpdated).toLocaleString()} · Straight-line distance</small></button>)}</section><section className="map-panel"><Suspense fallback={<div className="map" role="status">Loading map…</div>}><ShelterMap shelters={shelters} selected={selected} onSelect={choose} /></Suspense>{current && <div className="map-caption"><b>{current.name}</b><span>{current.status} · {current.availableCapacity} spaces · {current.stale ? "Stale update" : "Recently updated"}</span></div>}</section></main>}
    {tab === "staff" && (session ? <main className="auth panel">
      <h1>Staff account</h1>
      <p>Open a workspace assigned to your account.</p>
      <div className="staff-workspaces">
        {session.roles.includes("operator") && <Button variant="outline" onClick={() => setTab("operator")}>Shelter operations</Button>}
        {session.roles.includes("ngo") && <Button variant="outline" onClick={() => setTab("ngo")}>NGO dashboard</Button>}
        {session.roles.some(role => role === "coordinator" || role === "field_team") && <Button variant="outline" onClick={openRescue}>Rescue operations</Button>}
        {session.roles.length === 0 && <Notice tone="warning">Ask your administrator to assign a staff role.</Notice>}
        <StaffSignOut />
      </div>
    </main> : <StaffLogin openTraining={openRescue} />)}
    {tab === "operator" && <StaffGate roles={["operator"]}><main className="ops"><div className="section-title"><div><h1>Shelter operations</h1><p>Update capacity and supplies as conditions change.</p></div>{!mockMode && <StaffSignOut />}</div><div className="ops-grid"><section className="panel"><label>Choose shelter<select value={selected} onChange={e => choose(e.target.value)}>{assignedShelters.map(s => <option key={s.shelterId} value={s.shelterId}>{s.name}</option>)}</select></label>{current && <><p>{current.availableCapacity} of {current.totalCapacity} spaces available</p><label>Current occupants<input type="number" min="0" max={current.totalCapacity} value={edit.occupied} onChange={e => setEdit(v => ({ ...v, occupied: Number(e.target.value) }))} /></label><label>Status<select value={edit.status} onChange={e => setEdit(v => ({ ...v, status: e.target.value as Shelter["status"] }))}><option>OPEN</option><option>FULL</option><option>CLOSED</option></select></label><h2>Supplies</h2>{(["foodServings", "waterLitres", "blankets"] as const).map(k => <label key={k}>{labels[k]}<input type="number" min="0" value={edit[k]} onChange={e => setEdit(v => ({ ...v, [k]: Number(e.target.value) }))} /></label>)}<button onClick={() => void save()}>Save shelter update</button></>}</section><section className="panel"><h2>Assigned shelters</h2>{assignedShelters.map(s => <button className="list-row" aria-pressed={selected === s.shelterId} key={s.shelterId} onClick={() => choose(s.shelterId)}><b>{s.name}</b><span>{s.status} · {s.availableCapacity} spaces</span></button>)}</section></div></main></StaffGate>}
    {tab === "ngo" && <StaffGate roles={["ngo"]}><main className="ops"><div className="section-title"><div><h1>Relief command</h1><p>Monitor space and supply shortages across shelters.</p></div><button className="secondary" onClick={() => void refresh()}>Refresh</button>{!mockMode && <StaffSignOut />}</div><div className="metrics"><div><strong>{analytics.open}</strong><span>Open shelters</span></div><div><strong>{analytics.availableSpaces}</strong><span>Available spaces</span></div><div><strong>{analytics.alerts}</strong><span>Supply alerts</span></div></div><div className="ops-grid"><section className="panel"><h2>Resource shortages</h2>{alerts.length === 0 && <p>No shortages detected.</p>}{alerts.map((a, i) => <article className={a.severity === "CRITICAL" ? "alert alert-critical" : "alert"} key={`${a.shelterId}-${a.resource}-${i}`}><Badge tone={a.severity === "CRITICAL" ? "critical" : "warning"}>{a.severity}</Badge><b>{a.shelterName}</b><p>{labels[a.resource]}: {a.current} available, {a.deficit} below threshold</p></article>)}</section><section className="panel"><h2>Relief summary</h2><p>{summary || "Generate a summary from current structured alerts."}</p><button onClick={() => void api.summary().then(v => setSummary(v.text)).catch(e => setMessage(String(e)))}>Generate summary</button><small>AI only summarizes verified alert data. Matching uses fixed rules.</small></section></div></main></StaffGate>}
  </div>;
}
