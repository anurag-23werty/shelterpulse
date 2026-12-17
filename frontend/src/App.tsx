import { useEffect, useState } from "react";
import { api } from "./api";
import type { Report, Shelter, PlanItem } from "./types";
import MapView from "./components/MapView";
import QueuePanel from "./components/QueuePanel";

// TODO(M4): Cognito login (Authenticator or custom form), role-based routing:
//   coordinator -> this console; field_team -> components/FieldView; Simulation + Audit tabs.
export default function App() {
  const [shelters, setShelters] = useState<Shelter[]>([]);
  const [queue, setQueue] = useState<Report[]>([]);
  const [plan, setPlan] = useState<PlanItem[]>([]);

  useEffect(() => {
    const load = () => { api.shelters().then(setShelters); api.queue().then(setQueue); };
    load();
    const id = setInterval(load, 10000);   // 10 s polling
    return () => clearInterval(id);
  }, []);

  return (
    <div className="layout">
      <header><h1>ShelterPulse</h1><span className="sub">Night coordinator console</span></header>
      <main>
        <MapView shelters={shelters} reports={queue} />
        <aside>
          <QueuePanel reports={queue} />
          <button onClick={() => api.plan().then((r: any) => setPlan(r.plan))}>Plan dispatch</button>
          {plan.map((p) => (
            <div className="plan" key={p.report}>
              <b>{p.team ?? "ESCALATE"}</b> -> {p.report} -> shelter {p.shelter ?? "-"} ({p.eta_min ?? "?"} min)
              <ul>{p.reasons.map((r, i) => <li key={i}>{r}</li>)}</ul>
            </div>
          ))}
        </aside>
      </main>
    </div>
  );
}
