import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import { StaffGate, StaffSignOut } from "../auth/StaffGate";
import { useStaff } from "../auth/staff";
import { Activity, ArrowLeft, ClipboardList, House, LayoutDashboard, MapPin, Plus, Radio, ShieldCheck, Truck } from "lucide-react";
import { backendConfigured, generatePlan, loadSnapshot, request, synthetic, type Snapshot } from "./api";
import { STALE_HOURS, type PlanItem, type Report, type Team } from "./types";
import { useWorkspace, type RescuePage } from "./workspace";
import { AuditLog, FieldAssignments, Simulation } from "./SupportingViews";
import { BrandMark } from "../components/BrandMark";
import NewCall from "./NewCall";
import { Badge, Button, Notice } from "../components/ui/primitives";
import { Sheet } from "../components/ui/Sheet";
import "./workspace.css";

const RescueMap = lazy(() => import("./RescueMap"));
const navigation = [
  ["Overview", LayoutDashboard], ["Rescue queue", ClipboardList], ["Dispatch", Radio],
  ["Shelters", House], ["Field teams", Truck], ["Simulation", Activity], ["Audit log", ShieldCheck],
] as const;
const factors = [
  ["vuln", "Vulnerability", 35], ["exposure", "Weather exposure", 30], ["waiting", "Waiting time", 15],
  ["cover", "Cover conditions", 12], ["repeat", "Repeat sightings", 8],
] as const;
const wait = (created: string) => Math.max(0, Math.floor((Date.now() - Date.parse(created)) / 60000));
const severity = (report: Report) => report.critical ? "Critical" : report.score >= 70 ? "High" : "Standard";

function CaseTable({ reports }: { reports: Report[] }) {
  const selectCase = useWorkspace(state => state.selectCase);
  if (!reports.length) return <p className="rescue-empty">No rescue cases match this view.</p>;
  return <div className="rescue-scroll"><table>
    <thead><tr><th>Case</th><th>Priority</th><th>Waiting</th><th>Group</th><th>Conditions</th><th>Status</th></tr></thead>
    <tbody>{reports.map(report => <tr key={report.report_id}>
      <td><Button variant="quiet" onClick={() => selectCase(report.report_id)}>{report.report_id}</Button></td>
      <td><Badge tone={report.critical ? "critical" : report.score >= 70 ? "warning" : "neutral"}>{severity(report)} · {report.score.toFixed(0)}</Badge></td>
      <td>{wait(report.created_at)} min</td><td>{report.group_size}</td>
      <td>{report.age_group} · {report.cover_type} cover</td><td>{report.status.replace(/_/g, " ")}</td>
    </tr>)}</tbody>
  </table></div>;
}

function CaseDetail({ report }: { report: Report }) {
  const select = useWorkspace(state => state.selectCase);
  return <Sheet title={`Case ${report.report_id}`} description={`${severity(report)} · ${report.score.toFixed(0)} / 100 · ${wait(report.created_at)} min waiting`} onClose={() => select(null)}>
    <p>{report.group_size} people · {report.age_group} · {report.cover_type} cover{report.injured_or_unwell ? " · injured or unwell" : ""}</p>
    <h3>Priority score breakdown</h3>
    {factors.map(([key, label, maximum]) => <div className="factor" key={key}>
      <span>{label}</span><strong>{report.breakdown[key] ?? "—"} / {maximum}</strong>
      {report.breakdown[key] !== undefined && <progress aria-label={label} value={report.breakdown[key]} max={maximum} />}
    </div>)}
    {report.explanation && <p>{report.explanation}</p>}
  </Sheet>;
}

function Dispatch({ shelters, onConfirmed }: { shelters: Snapshot["shelters"]; onConfirmed: () => void }) {
  const [plan, setPlan] = useState<PlanItem[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [reviewed, setReviewed] = useState(false);
  async function run(confirm: boolean) {
    setBusy(true);
    setMessage("");
    try {
      if (confirm) {
        await request("/dispatch/confirm", { plan });
        setPlan(null);
        setReviewed(false);
        setMessage("Dispatch confirmed.");
        onConfirmed();
      } else {
        setReviewed(false);
        setPlan(await generatePlan());
      }
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Dispatch request failed.");
    } finally {
      setBusy(false);
    }
  }
  return <section className="rescue-panel"><h2>Dispatch plan</h2>
    <p>Review team, shelter suitability and estimated travel before confirming.</p>
    <Button variant="dispatch" disabled={busy} onClick={() => void run(false)}>Generate dispatch plan</Button>
    {message && <p role="status">{message}</p>}
    {plan?.length === 0 && <p>No assignments were proposed.</p>}
    {plan?.map(item => <article className="dispatch-row" key={item.report}>
      <h3>{item.report} · {item.team ?? "Escalate"}</h3>
      <p>{shelters.find(shelter => shelter.shelter_code === item.shelter)?.name ?? item.shelter ?? "No suitable shelter"} · {item.eta_min === null ? "ETA unavailable" : `${item.eta_min} min`}</p>
      <ul>{item.reasons.map(reason => <li key={reason}>{reason}</li>)}</ul>
    </article>)}
    {Boolean(plan?.some(item => item.team)) && (synthetic ? <p>Sample plans cannot create assignments.</p> :
      <><label><input type="checkbox" checked={reviewed} onChange={event => setReviewed(event.target.checked)} /> I reviewed the proposed assignments</label>
      <Button variant="dispatch" disabled={!reviewed || busy} onClick={() => void run(true)}>Confirm dispatch</Button></>)}
  </section>;
}

function Shelters({ shelters }: { shelters: Snapshot["shelters"] }) {
  const [search, setSearch] = useState("");
  const matches = shelters.filter(shelter => `${shelter.name} ${shelter.shelter_code}`.toLowerCase().includes(search.trim().toLowerCase()));
  return <section className="rescue-panel"><label>Search shelters<input value={search} onChange={event => setSearch(event.target.value)} /></label>
    {matches.length === 0 ? <p>No shelters match your search.</p> : <div className="rescue-scroll"><table>
      <thead><tr><th>Shelter</th><th>Eligibility</th><th>Capacity</th><th>Last occupancy</th><th>Forecast free beds</th><th>Report age</th></tr></thead>
      <tbody>{matches.map(shelter => <tr key={shelter.shelter_code}>
        <td>{shelter.name}</td><td>{shelter.purpose}</td><td>{shelter.capacity}</td><td>{shelter.last_night_occ ?? "Unknown"}</td>
        <td>{shelter.forecast && shelter.stale_hours <= STALE_HOURS ? `${shelter.forecast.p10}–${shelter.forecast.p90} · conservative ${shelter.forecast.p10}` : "Unverified"}</td>
        <td>{Number.isFinite(shelter.stale_hours) ? `${shelter.stale_hours.toFixed(1)} h` : "Unknown"}{shelter.stale_hours > STALE_HOURS ? " · stale" : ""}</td>
      </tr>)}</tbody>
    </table></div>}
  </section>;
}

const jobSteps = { assigned: "Waiting for the team to accept", accepted: "On the way to the pickup", on_site: "With the group" };

function FieldTeams({ teams }: { teams: Team[] | null }) {
  if (!teams) return <Notice tone="critical" className="rescue-notice" role="alert">Field teams could not be loaded. Select Refresh data to try again.</Notice>;
  if (!teams.length) return <section className="rescue-panel"><p className="rescue-empty">No field teams are set up.</p></section>;
  return <section className="rescue-panel"><h2>{teams.filter(team => team.status === "free").length} of {teams.length} teams free</h2>
    <div className="rescue-scroll"><table>
      <thead><tr><th>Team</th><th>Status</th><th>Current job</th><th>Case</th><th>People</th><th>Going to</th><th>Last update</th></tr></thead>
      <tbody>{teams.map(({ team_id, status, job }) => <tr key={team_id}>
        <td>{team_id.replace(/^team_/, "Team ")}</td>
        <td><Badge tone={status === "free" ? "success" : "warning"}>{status === "free" ? "Free" : "Busy"}</Badge></td>
        <td>{job ? jobSteps[job.status] : "—"}</td><td>{job?.report_id ?? "—"}</td><td>{job?.people ?? "—"}</td><td>{job?.shelter ?? "—"}</td>
        <td>{job ? `${wait(job.since)} min ago` : "—"}</td>
      </tr>)}</tbody>
    </table></div>
  </section>;
}

export default function RescueWorkspace({ exit }: { exit: () => void }) {
  const { session } = useStaff();
  const roles = session?.roles ?? [];
  if (!synthetic && (!backendConfigured || !roles.includes("coordinator"))) {
    return <div className="rescue-shell rescue-role-view"><div className="rescue-content">
      <header className="rescue-header"><h1>Rescue operations</h1><Button variant="outline" onClick={exit}>Shelter services</Button></header>
      {!backendConfigured ? <p>The rescue API has not been configured for this deployment.</p> :
        <StaffGate roles={["coordinator", "field_team", "ngo"]}>
          {roles.includes("field_team") ? <FieldAssignments /> : <Simulation />}
          <StaffSignOut />
        </StaffGate>}
    </div></div>;
  }
  return <CoordinatorWorkspace exit={exit} />;
}

function CoordinatorWorkspace({ exit }: { exit: () => void }) {
  const { page, search, severity: filter, selectedCase, navigate, searchCases, filterSeverity, selectCase } = useWorkspace();
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [error, setError] = useState("");
  const [revision, refresh] = useState(0);
  const [adding, setAdding] = useState(false);
  const [saved, setSaved] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    setError("");
    if (!["Overview", "Rescue queue", "Dispatch", "Shelters", "Field teams"].includes(page)) return () => controller.abort();
    loadSnapshot(controller.signal).then(data => {
      if (!controller.signal.aborted) setSnapshot(data);
    }).catch((failure: Error) => {
      if (!controller.signal.aborted) setError(failure.message);
    });
    return () => controller.abort();
  }, [page, revision]);
  const reports = useMemo(() => [...(snapshot?.reports ?? [])].sort((a, b) => Number(b.critical) - Number(a.critical) || b.score - a.score), [snapshot]);
  const shelters = snapshot?.shelters;
  const selected = reports.find(report => report.report_id === selectedCase);
  const filtered = reports.filter(report =>
    report.report_id.toLowerCase().includes(search.trim().toLowerCase()) &&
    (filter === "all" || severity(report).toLowerCase() === filter));
  const stats = [
    ["Critical cases", snapshot ? reports.filter(report => report.critical).length : "—", Activity],
    ["Pending reports", snapshot ? reports.filter(report => report.status === "open").length : "—", ClipboardList],
    ["Available teams", snapshot?.teams?.filter(team => team.status === "free").length ?? "—", Truck],
    ["Shelters with forecast space", shelters?.filter(s => s.stale_hours <= STALE_HOURS && (s.forecast?.p10 ?? 0) > 0).length ?? "—", House],
  ] as const;
  function go(next: RescuePage) { setSaved(""); navigate(next); }
  return <div className="rescue-shell">
    <aside className="rescue-sidebar">
      <div className="rescue-brand"><BrandMark /><div>REFUAR<small>Rescue operations</small></div></div>
      <nav aria-label="Rescue operations">{navigation.map(([item, Icon]) => <button key={item} aria-current={item === page ? "page" : undefined} onClick={() => go(item)}><Icon size={18} aria-hidden="true" />{item}</button>)}</nav>
      <button className="rescue-back" onClick={exit}><ArrowLeft size={16} aria-hidden="true" /> Shelter services</button>
    </aside>
    <main className="rescue-content">
      <header className="rescue-header"><div><h1>{page}</h1><p>Night response · Delhi</p></div>
        <div className="rescue-header-meta"><span>{synthetic ? "Training workspace" : "Coordinator workspace"}</span><Button variant="dispatch" onClick={() => { setSaved(""); setAdding(true); }}><Plus size={16} aria-hidden="true" /> New rescue call</Button><Button variant="outline" onClick={() => refresh(value => value + 1)}>Refresh data</Button>{!synthetic && <StaffSignOut />}</div>
      </header>
      {synthetic && <Notice tone="warning" className="rescue-notice">Synthetic case and shelter records. Use this workspace for training and review.</Notice>}
      {saved && <Notice tone="success" className="rescue-notice" role="status">Call {saved} is in the rescue queue.</Notice>}
      {error ? <Notice tone="critical" className="rescue-notice" role="alert">{error}</Notice> : !snapshot && <p role="status">Loading rescue data…</p>}
      {page === "Overview" && <>
        <div className="rescue-kpis">{stats.map(([label, count, Icon]) => <section className="rescue-kpi" key={label}><Icon size={18} aria-hidden="true" /><strong>{count}</strong><span>{label}</span></section>)}</div>
        {snapshot && <section className="rescue-panel"><div className="rescue-panel-heading"><h2><MapPin size={18} aria-hidden="true" /> Operations map</h2><span>Cases in amber or red · shelter status by availability</span></div>
          <Suspense fallback={<p role="status">Loading map…</p>}><RescueMap reports={reports} shelters={snapshot.shelters} /></Suspense>
        </section>}
        <section className="rescue-panel"><div className="rescue-panel-heading"><h2>Priority queue</h2><Button variant="outline" onClick={() => go("Rescue queue")}>View queue</Button></div><CaseTable reports={reports.slice(0, 5)} /></section>
      </>}
      {page === "Rescue queue" && <section className="rescue-panel">
        <div className="rescue-filters"><label>Case ID<input type="search" value={search} onChange={event => searchCases(event.target.value)} /></label>
          <label>Severity<select value={filter} onChange={event => filterSeverity(event.target.value as typeof filter)}><option value="all">All priorities</option><option value="critical">Critical</option><option value="high">High</option></select></label></div>
        <CaseTable reports={filtered} />
      </section>}
      {page === "Dispatch" && <Dispatch shelters={shelters ?? []} onConfirmed={() => refresh(value => value + 1)} />}
      {page === "Shelters" && <Shelters shelters={shelters ?? []} />}
      {page === "Field teams" && snapshot && <FieldTeams teams={snapshot.teams} />}
      {page === "Simulation" && <Simulation />}
      {page === "Audit log" && <AuditLog />}
    </main>
    {adding && <NewCall onClose={() => setAdding(false)} onSaved={id => { setAdding(false); setSaved(id); searchCases(""); filterSeverity("all"); navigate("Rescue queue"); refresh(value => value + 1); selectCase(id); }} />}
    {selected && <CaseDetail key={selected.report_id} report={selected} />}
  </div>;
}
