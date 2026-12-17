import type { Report } from "../types";

export default function QueuePanel({ reports }: { reports: Report[] }) {
  return (
    <section>
      <h2>Priority queue</h2>
      {reports.map((r) => (
        <div className={`card ${r.critical ? "critical" : ""}`} key={r.report_id}>
          <div className="score">{Math.round(r.score)}</div>
          <div>
            <div>{r.age_group}, {r.gender}, group {r.group_size}, {r.cover_type}</div>
            <div className="bars">
              {Object.entries(r.breakdown).map(([k, v]) => (
                <span key={k} className={`bar ${k}`} style={{ width: `${v * 2}px` }} title={`${k} ${v}`} />
              ))}
            </div>
            <small>{r.explanation}</small>
          </div>
        </div>
      ))}
    </section>
  );
}
