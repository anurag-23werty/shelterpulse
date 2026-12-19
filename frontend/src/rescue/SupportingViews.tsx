import { useEffect, useState } from "react";
import { request, synthetic } from "./api";
import type { Report } from "./types";

type FieldStatus = "accepted" | "on_site" | "placed" | "not_found";
interface Assignment {
  assignment_id: string;
  status: "assigned" | FieldStatus;
  shelter_code: string;
  report: Report;
}
interface AuditEvent { sk: string; actor: string; action: string }
interface Metrics { hp_wait_min: number; hp_over_30_pct: number; wrong_shelter_trips: number; placed: number }

function useRead<T>(path: string, revision = 0) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState("");
  useEffect(() => {
    if (synthetic) return;
    const controller = new AbortController();
    request<T>(path, undefined, controller.signal).then(result => {
      if (!controller.signal.aborted) { setData(result); setError(""); }
    }).catch((failure: Error) => { if (!controller.signal.aborted) setError(failure.message); });
    return () => controller.abort();
  }, [path, revision]);
  return { data, error };
}

export function FieldAssignments() {
  const [revision, refresh] = useState(0);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const { data, error } = useRead<Assignment[]>("/my/assignments", revision);
  async function update(id: string, status: FieldStatus) {
    setBusy(true);
    try {
      await request(`/assignments/${encodeURIComponent(id)}/status`, { status });
      setMessage("Status updated.");
      refresh(value => value + 1);
    } catch (failure) {
      setMessage(failure instanceof Error ? failure.message : "Status update failed.");
    } finally {
      setBusy(false);
    }
  }
  return <section className="rescue-panel"><h2>My assignments</h2>
    {message && <p role="status">{message}</p>}
    {error && <p role="alert">{error}</p>}
    {synthetic ? <p>Field assignments are available when signed in to the rescue service.</p> :
      !error && !data ? <p role="status">Loading assignments…</p> : data?.length === 0 && <p>No cases are assigned to your team.</p>}
    {data?.map(item => {
      const next: FieldStatus[] = item.status === "assigned" ? ["accepted"] : item.status === "accepted" ? ["on_site", "not_found"] : item.status === "on_site" ? ["placed", "not_found"] : [];
      return <article className="dispatch-row" key={item.assignment_id}>
        <h3>{item.report.report_id} · {item.status.replace(/_/g, " ")}</h3>
        <p>{item.report.group_size} people · Shelter {item.shelter_code}{item.report.injured_or_unwell ? " · Medical attention indicated" : ""}</p>
        <p><a href={`https://www.openstreetmap.org/?mlat=${item.report.lat}&mlon=${item.report.lon}#map=17/${item.report.lat}/${item.report.lon}`} target="_blank" rel="noreferrer">Open pickup location</a></p>
        <div className="field-actions">{next.map(status => <button className="rescue-primary" key={status} disabled={busy} onClick={() => void update(item.assignment_id, status)}>{({ accepted: "Accept", on_site: "On site", placed: "Placed", not_found: "Not found" })[status]}</button>)}</div>
      </article>;
    })}
  </section>;
}

export function AuditLog() {
  const { data, error } = useRead<AuditEvent[]>("/audit");
  const [filter, setFilter] = useState("");
  const events = data?.filter(event => event.action.toLowerCase().includes(filter.trim().toLowerCase()));
  return <section className="rescue-panel"><h2>Dispatch audit</h2>
    {error && <p role="alert">{error}</p>}
    {synthetic ? <p>No operational audit events in the training workspace.</p> : !data && !error && <p role="status">Loading audit events…</p>}
    {data && <>
      <label>Filter by action<input type="search" value={filter} onChange={event => setFilter(event.target.value)} /></label>
      {events?.length ? <div className="rescue-scroll"><table><thead><tr><th>Timestamp</th><th>Action</th><th>Actor</th></tr></thead>
        <tbody>{events.map(event => <tr key={event.sk}><td>{event.sk.split("#")[0]}</td><td>{event.action.replace(/_/g, " ")}</td><td>{event.actor}</td></tr>)}</tbody></table></div> : <p>No audit events match.</p>}
    </>}
  </section>;
}

export function Simulation() {
  const { data, error } = useRead<{ policies?: Record<string, Metrics>; nights?: number }>("/sim/compare");
  const names: Record<string, string> = { own_area: "DUSIB today (own area)", fcfs: "First come, first served", nearest: "Newest call, nearest team", shelterpulse: "ShelterPulse" };
  return <section className="rescue-panel"><h2>Policy comparison</h2>
    {error && <p role="alert">{error}</p>}
    {synthetic || (data && !data.policies) ? <p>No simulation results have been published.</p> : !data && !error && <p role="status">Loading simulation results…</p>}
    {data?.policies && <>
      <p>Simulated results from {data.nights ?? "an unspecified number of"} nights.</p>
      <div className="rescue-scroll"><table><thead><tr><th>Policy</th><th>Mean high-priority wait</th><th>Waited over 30 min</th><th>Wrong-shelter trips</th><th>Placed per night</th></tr></thead>
        <tbody>{Object.entries(data.policies).map(([key, metrics]) => <tr key={key}><td>{names[key] ?? key}</td><td>{metrics.hp_wait_min} min</td><td>{metrics.hp_over_30_pct}%</td><td>{metrics.wrong_shelter_trips}</td><td>{metrics.placed}</td></tr>)}</tbody></table></div>
    </>}
  </section>;
}
