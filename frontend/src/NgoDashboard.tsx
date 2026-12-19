import { useEffect, useState } from "react";
import { Badge, Button, Notice } from "./components/ui/primitives";
import { mockMode, nightOverview } from "./api";
import type { NightGroup, NightOverview, OverviewShelter } from "./types";

const purposes: Record<string, string> = { general: "Open to all", women: "Women", family: "Families", children: "Children", other: "Special purpose" };
const num = (n: number) => n.toLocaleString("en-IN");
const day = (iso: string) => new Date(iso + "T00:00:00Z").toLocaleDateString("en-IN", { timeZone: "UTC", day: "numeric", month: "long" });
const SHORT = 10;

function Groups({ caption, first, rows, label }: { caption: string; first: string; rows: NightGroup[]; label?: Record<string, string> }) {
  return <section className="panel"><h2>{caption}</h2><div className="table-scroll"><table>
    <thead><tr><th scope="col">{first}</th><th scope="col">Expected free beds</th><th scope="col">Slept there, last report</th><th scope="col">Total beds</th><th scope="col">Nearly full</th><th scope="col">Not reporting</th></tr></thead>
    <tbody>{rows.map(g => <tr key={g.name}><th scope="row">{label?.[g.name] ?? g.name}</th>
      {g.reporting === 0 ? <td colSpan={3}>No recent reports</td> : <>
        <td><b>{num(g.bedsExpected)}</b>{g.capacity > 0 && <meter aria-label={`${Math.round(100 * g.bedsExpected / g.capacity)}% of beds expected free`} min={0} max={1} value={Math.min(1, g.bedsExpected / g.capacity)} />}</td>
        <td>{num(g.occupied)}</td><td>{num(g.capacity)}</td></>}
      <td>{g.nearlyFull || "—"}</td><td>{g.shelters - g.reporting || "—"}</td></tr>)}</tbody>
  </table></div></section>;
}

function List({ title, note, rows, detail }: { title: string; note: string; rows: OverviewShelter[]; detail: (s: OverviewShelter) => React.ReactNode }) {
  const [all, setAll] = useState(false);
  return <section className="panel"><h2>{title} <span className="count">{rows.length}</span></h2><p>{note}</p>
    <ul className="shelter-list">{(all ? rows : rows.slice(0, SHORT)).map(s => <li key={s.code}><div><b>{s.name}</b><small>{s.district} · {purposes[s.purpose] ?? s.purpose}</small></div>{detail(s)}</li>)}</ul>
    {rows.length > SHORT && <Button variant="outline" aria-expanded={all} onClick={() => setAll(v => !v)}>{all ? "Show fewer" : `Show all ${rows.length}`}</Button>}
  </section>;
}

export default function NgoDashboard() {
  const [data, setData] = useState<NightOverview | null>(null);
  const [error, setError] = useState(false);
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    if (mockMode) return;
    let current = true;
    const load = () => nightOverview().then(d => { if (current) { setData(d); setError(false); } }).catch(() => { if (current) setError(true); });
    void load();
    const timer = setInterval(() => void load(), 5 * 60000);
    return () => { current = false; clearInterval(timer); };
  }, [revision]);

  if (mockMode) return <Notice>The NGO dashboard needs the live backend. It has no sample data.</Notice>;
  const t = data?.total;
  return <>
    <div className="section-title"><div><h1>Delhi shelters tonight</h1><p>Where there is space, where it is running out, and who is not reporting.</p></div><Button variant="outline" onClick={() => setRevision(v => v + 1)}>Refresh</Button></div>
    {error && <Notice tone="warning" role="alert">{data ? "We could not refresh. These numbers may be out of date." : "We could not load the dashboard. Please try again in a minute."}</Notice>}
    {!data && !error && <p role="status">Loading shelter data…</p>}
    {data && t && <>
      {data.night && <p>Bed forecast for the night of {day(data.night)}{data.updatedAt && `, updated ${new Date(data.updatedAt).toLocaleString("en-IN", { timeZone: "Asia/Kolkata", day: "numeric", month: "short", hour: "numeric", minute: "2-digit" })}`}.</p>}
      <div className="metrics four">
        <div><strong>{num(t.bedsExpected)}</strong><span>Expected free beds</span></div>
        <div><strong>{num(t.nearlyFull)}</strong><span>Shelters nearly full</span></div>
        <div><strong>{num(t.overCapacity)}</strong><span>Reported more people than beds</span></div>
        <div><strong>{num(t.shelters - t.reporting)}</strong><span>Not reporting, of {num(t.shelters)}</span></div>
      </div>
      <Groups caption="By district, least space first" first="District" rows={data.districts} />
      <Groups caption="By who the shelter is for" first="For" rows={data.purposes} label={purposes} />
      <div className="ops-grid">
        <List title="Nearly full" note="10% or fewer of the beds expected free. Most crowded first." rows={data.full} detail={s => <div className="list-end"><Badge tone={s.overCapacity ? "critical" : "warning"}>{s.overCapacity ? "Over capacity" : `${s.bedsExpected} free`}</Badge><small>{s.occupied} people, {s.capacity} beds{s.lastNight && `, ${day(s.lastNight)}`}</small></div>} />
        <List title="Not reporting" note="No report in the last week. They may be closed, or open and not updating. Call or visit to check." rows={data.silent} detail={s => <div className="list-end"><small>{s.capacity ? `${s.capacity} beds` : "Beds not listed"}</small></div>} />
      </div>
      <small className="source">Source: occupancy reports published by the Delhi Urban Shelter Improvement Board (DUSIB). Free beds are our forecast, not a live count. Shelters that are not reporting are left out of the bed totals.{t.bedsUnknown > 0 && ` DUSIB lists no bed count for ${t.bedsUnknown} reporting ${t.bedsUnknown === 1 ? "shelter" : "shelters"}, so we cannot say how full they are.`}</small>
    </>}
  </>;
}
