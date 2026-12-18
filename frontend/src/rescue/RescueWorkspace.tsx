import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import { fetchAuthSession, signIn } from "aws-amplify/auth";
import { Activity, ArrowLeft, ClipboardList, House, LayoutDashboard, MapPin, Radio, ShieldCheck, Truck } from "lucide-react";
import { backendConfigured, generatePlan, loadSnapshot, request, synthetic, type Snapshot } from "./api";
import type { PlanItem, Report } from "./types";
import { useWorkspace, type RescuePage } from "./workspace";
import { AuditLog, FieldAssignments, Simulation } from "./SupportingViews";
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
        <td>{shelter.forecast && shelter.stale_hours <= 6 ? `${shelter.forecast.p10}–${shelter.forecast.p90} · conservative ${shelter.forecast.p10}` : "Unverified"}</td>
        <td>{Number.isFinite(shelter.stale_hours) ? `${shelter.stale_hours.toFixed(1)} h` : "Unknown"}{shelter.stale_hours > 6 ? " · stale" : ""}</td>
      </tr>)}</tbody>
    </table></div>}
  </section>;
}

type Access = "coordinator" | "field_team" | "ngo_viewer" | "signed-out";

async function getAccess(): Promise<Access> {
  const token = (await fetchAuthSession()).tokens?.idToken;
  if (!token) return "signed-out";
  const groups = token.payload["cognito:groups"];
  if (Array.isArray(groups)) {
    if (groups.includes("coordinator")) return "coordinator";
    if (groups.includes("field_team")) return "field_team";
    if (groups.includes("ngo_viewer")) return "ngo_viewer";
  }
  return "signed-out";
}

export default function RescueWorkspace({ exit }: { exit: () => void }) {
  const [role, setRole] = useState<Access | null>(synthetic ? "coordinator" : null);
  const [authMessage, setAuthMessage] = useState("");
  const [signingIn, setSigningIn] = useState(false);
  useEffect(() => {
    if (synthetic || !backendConfigured) return;
    let active = true;
    getAccess().then(access => { if (active) setRole(access); })
      .catch(() => { if (active) setRole("signed-out"); });
    return () => { active = false; };
  }, []);

  if (!synthetic && !backendConfigured) return <main className="rescue-content">
    <h1>Rescue operations</h1><p>The rescue API has not been configured for this site.</p>
    <Button variant="outline" onClick={exit}>Back to shelter services</Button>
  </main>;
  if (role === null) return <p role="status">Checking access…</p>;
  if (role === "signed-out") return <main className="rescue-content">
    <h1>Rescue operations</h1>
    <form className="rescue-panel" onSubmit={event => {
      event.preventDefault();
      const fields = new FormData(event.currentTarget);
      setSigningIn(true);
      setAuthMessage("");
      void signIn({ username: String(fields.get("email")), password: String(fields.get("password")) })
        .then(async result => {
          if (!result.isSignedIn) { setAuthMessage("Complete account setup with your administrator before signing in."); return; }
          const access = await getAccess();
          if (access === "signed-out") setAuthMessage("This account has no rescue operations role.");
          setRole(access);
        }).catch(() => setAuthMessage("Sign-in failed. Check your credentials or contact your administrator."))
        .finally(() => setSigningIn(false));
    }}>
      <label>Email<input name="email" type="email" autoComplete="username" required /></label>
      <label>Password<input name="password" type="password" autoComplete="current-password" required /></label>
      <Button type="submit" disabled={signingIn}>Sign in</Button>
      {authMessage && <p role="alert">{authMessage}</p>}
    </form>
    <Button variant="outline" onClick={exit}>Back to shelter services</Button>
  </main>;
  if (role !== "coordinator") return <div className="rescue-shell rescue-role-view"><main className="rescue-content">
    <header className="rescue-header"><h1>{role === "field_team" ? "Field team" : "Simulation"}</h1><Button variant="outline" onClick={exit}>Shelter services</Button></header>
    {role === "field_team" ? <FieldAssignments /> : <Simulation />}
  </main></div>;
  return <CoordinatorWorkspace exit={exit} />;
}

function CoordinatorWorkspace({ exit }: { exit: () => void }) {
  const { page, search, severity: filter, selectedCase, navigate, searchCases, filterSeverity } = useWorkspace();
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [error, setError] = useState("");
  const [revision, refresh] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    setError("");
    if (!["Overview", "Rescue queue", "Dispatch", "Shelters"].includes(page)) return () => controller.abort();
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
    ["Available teams", snapshot?.readiness?.availableTeams ?? "—", Truck],
    ["Shelters with forecast space", shelters?.filter(s => s.stale_hours <= 6 && (s.forecast?.p10 ?? 0) > 0).length ?? "—", House],
  ] as const;
  function go(next: RescuePage) { navigate(next); }
  return <div className="rescue-shell">
    <aside className="rescue-sidebar">
      <div className="rescue-brand"><House size={22} /><div>REFUAR<small>Rescue operations</small></div></div>
      <nav aria-label="Rescue operations">{navigation.map(([item, Icon]) => <button key={item} aria-current={item === page ? "page" : undefined} onClick={() => go(item)}><Icon size={18} aria-hidden="true" />{item}</button>)}</nav>
      <button className="rescue-back" onClick={exit}><ArrowLeft size={16} aria-hidden="true" /> Shelter services</button>
    </aside>
    <main className="rescue-content">
      <header className="rescue-header"><div><h1>{page}</h1><p>Night response · Delhi</p></div>
        <div className="rescue-header-meta"><span>{synthetic ? "Training workspace" : "Coordinator workspace"}</span><Button variant="outline" onClick={() => refresh(value => value + 1)}>Refresh data</Button></div>
      </header>
      {synthetic && <Notice tone="warning" className="rescue-notice">Synthetic case and shelter records. Use this workspace for training and review.</Notice>}
      {error ? <Notice tone="critical" className="rescue-notice" role="alert">{error}</Notice> : !snapshot && <p role="status">Loading rescue dataâ€¦</p>}
      {page === "Overview" && <>
        <div className="rescue-kpis">{stats.map(([label, count, Icon]) => <section className="rescue-kpi" key={label}><Icon size={18} aria-hidden="true" /><strong>{count}</strong><span>{label}</span></section>)}</div>
        {snapshot && <section className="rescue-panel"><div className="rescue-panel-heading"><h2><MapPin size={18} aria-hidden="true" /> Operations map</h2><span>Cases in amber or red · shelter status by availability</span></div>
          <Suspense fallback={<p role="status">Loading mapâ€¦</p>}><RescueMap reports={reports} shelters={snapshot.shelters} /></Suspense>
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
      {page === "Field teams" && <section className="rescue-panel"><h2>Field team availability</h2><p>{snapshot?.readiness ? `${snapshot.readiness.availableTeams} teams available in this training workspace.` : "Team availability is not exposed by the rescue API. Use Dispatch to request assignments from available teams."}</p></section>}
      {page === "Simulation" && <Simulation />}
      {page === "Audit log" && <AuditLog />}
    </main>
    {selected && <CaseDetail key={selected.report_id} report={selected} />}
  </div>;
}
