import { lazy, Suspense, useEffect, useState } from "react";
import { StaffGate, StaffLogin, StaffSignOut } from "./auth/StaffGate";
import { useStaff } from "./auth/staff";
import { Button, Notice } from "./components/ui/primitives";
import { api, mockMode } from "./api";
import { open, usePath } from "./navigation";
import { BrandMark } from "./components/BrandMark";
import FindShelter from "./FindShelter";
import NgoDashboard from "./NgoDashboard";
import type { Shelter } from "./types";

const labels: Record<string, string> = { foodServings: "Food servings", waterLitres: "Water litres", blankets: "Blankets" };
const tabs = ["find", "operator", "ngo", "staff"] as const;
type Tab = (typeof tabs)[number];
const setTab = (tab: Tab) => open(tab === "find" ? "" : tab);
const openRescue = () => open("rescue/overview");

const RescueWorkspace = lazy(() => import("./rescue/RescueWorkspace"));

export default function App() {
  const [section] = usePath().split("/");
  return section === "rescue"
    ? <Suspense fallback={<p role="status">Loading rescue operations…</p>}><RescueWorkspace exit={() => open("")} /></Suspense>
    : <ShelterServices tab={tabs.find(tab => tab === section) ?? "find"} />;
}

function ShelterServices({ tab }: { tab: Tab }) {
  const [selected, setSelected] = useState("SH001");
  const [message, setMessage] = useState("");
  const { session } = useStaff();
  const canOperate = mockMode || Boolean(session?.roles.includes("operator"));
  const [assignedShelters, setAssignedShelters] = useState<Shelter[]>([]);
  const [edit, setEdit] = useState({ occupied: 0, status: "OPEN" as Shelter["status"], foodServings: 0, waterLitres: 0, blankets: 0 });
  const current = assignedShelters.find(s => s.shelterId === selected);

  const refresh = async () => {
    try {
      if (tab === "operator" && canOperate) {
        const own = await api.operatorShelters();
        setAssignedShelters(own);
        setSelected(previous => own.some(shelter => shelter.shelterId === previous) ? previous : own[0]?.shelterId ?? "");
        return;
      }
    } catch (e) { setMessage(String(e)); }
  };
  useEffect(() => { void refresh(); const timer = setInterval(() => void refresh(), 10000); return () => clearInterval(timer); }, [tab, canOperate, session?.subject]);
  useEffect(() => { if (current) setEdit({ occupied: current.occupied, status: current.status, ...current.resources }); }, [selected, current?.version]);
  const choose = (id: string) => setSelected(id);
  const save = async () => { if (!current) return; try { let updated = await api.update(current.shelterId, current.version, { occupied: edit.occupied, status: edit.status }); updated = await api.resources(current.shelterId, updated.version, { foodServings: edit.foodServings, waterLitres: edit.waterLitres, blankets: edit.blankets }); setMessage(`${updated.name} updated.`); await refresh(); } catch (e) { setMessage(String(e)); } };

  return <div className="app">
    <header className="top"><div><div className="brand"><BrandMark /><div>REFUAR<small>Delhi night shelters</small></div></div></div><nav aria-label="Main navigation"><button className={tab === "find" ? "active" : ""} aria-pressed={tab === "find"} onClick={() => { setMessage(""); setTab("find"); }}>Find shelter</button><button className={tab === "operator" ? "active" : ""} aria-pressed={tab === "operator"} onClick={() => setTab("operator")}>Operator</button><button className={tab === "ngo" ? "active" : ""} aria-pressed={tab === "ngo"} onClick={() => setTab("ngo")}>NGO dashboard</button><button onClick={openRescue}>Rescue operations</button><button className="staff-nav" aria-current={tab === "staff" ? "page" : undefined} onClick={() => setTab("staff")}>{session ? "Staff account" : "Staff sign in"}</button></nav></header>
    {tab !== "operator"
      ? <Notice className="banner" tone="warning"><b>Student prototype, not an official service.</b> Beds can fill up at any time. In an emergency call 112.</Notice>
      : <Notice className="banner" tone="warning"><b>Demo page with simulated shelters.</b> These are not real shelters or supplies.{mockMode && <span>Changes stay in this browser</span>}</Notice>}
    {message && <Notice className="notice" role="status">{message}</Notice>}
    {tab === "find" && <FindShelter />}
    {tab === "staff" && (session ? <main className="auth panel">
      <h1>Staff account</h1>
      <p>Open a workspace assigned to your account.</p>
      <div className="staff-workspaces">
        {session.roles.includes("operator") && <Button variant="outline" onClick={() => setTab("operator")}>Shelter operations</Button>}
        {session.roles.some(role => role === "ngo" || role === "coordinator") && <Button variant="outline" onClick={() => setTab("ngo")}>NGO dashboard</Button>}
        {session.roles.some(role => role === "coordinator" || role === "field_team") && <Button variant="outline" onClick={openRescue}>Rescue operations</Button>}
        {session.roles.length === 0 && <Notice tone="warning">Ask your administrator to assign a staff role.</Notice>}
        <StaffSignOut />
      </div>
    </main> : <StaffLogin openTraining={openRescue} />)}
    {tab === "operator" && <StaffGate roles={["operator"]}><main className="ops"><div className="section-title"><div><h1>Shelter operations</h1><p>Update capacity and supplies as conditions change.</p></div>{!mockMode && <StaffSignOut />}</div><div className="ops-grid"><section className="panel"><label>Choose shelter<select value={selected} onChange={e => choose(e.target.value)}>{assignedShelters.map(s => <option key={s.shelterId} value={s.shelterId}>{s.name}</option>)}</select></label>{current && <><p>{current.availableCapacity} of {current.totalCapacity} spaces available</p><label>Current occupants<input type="number" min="0" max={current.totalCapacity} value={edit.occupied} onChange={e => setEdit(v => ({ ...v, occupied: Number(e.target.value) }))} /></label><label>Status<select value={edit.status} onChange={e => setEdit(v => ({ ...v, status: e.target.value as Shelter["status"] }))}><option>OPEN</option><option>FULL</option><option>CLOSED</option></select></label><h2>Supplies</h2>{(["foodServings", "waterLitres", "blankets"] as const).map(k => <label key={k}>{labels[k]}<input type="number" min="0" value={edit[k]} onChange={e => setEdit(v => ({ ...v, [k]: Number(e.target.value) }))} /></label>)}<button onClick={() => void save()}>Save shelter update</button></>}</section><section className="panel"><h2>Assigned shelters</h2>{assignedShelters.map(s => <button className="list-row" aria-pressed={selected === s.shelterId} key={s.shelterId} onClick={() => choose(s.shelterId)}><b>{s.name}</b><span>{s.status} · {s.availableCapacity} spaces</span></button>)}</section></div></main></StaffGate>}
    {tab === "ngo" && <StaffGate roles={["ngo", "coordinator"]}><main className="ops"><NgoDashboard />{!mockMode && <StaffSignOut />}</main></StaffGate>}
  </div>;
}
