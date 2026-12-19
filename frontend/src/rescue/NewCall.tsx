import { lazy, Suspense, useState, type FormEvent } from "react";
import { Button, Notice } from "../components/ui/primitives";
import { Sheet } from "../components/ui/Sheet";
import { request, synthetic } from "./api";
import type { Point } from "./LocationPicker";
import type { Report } from "./types";

const LocationPicker = lazy(() => import("./LocationPicker"));
const inDelhi = (p: Point) => p.lat >= 28.35 && p.lat <= 28.95 && p.lon >= 76.8 && p.lon <= 77.4;

/** Field names and limits match src/shelterpulse/new_report.py, which checks them again. */
export default function NewCall({ onClose, onSaved }: { onClose: () => void; onSaved: (id: string) => void }) {
  const [point, setPoint] = useState<Point | null>(null);
  const [size, setSize] = useState(1);
  const [age, setAge] = useState("");
  const [gender, setGender] = useState("");
  const [cover, setCover] = useState("");
  const [flags, setFlags] = useState({ is_family: false, with_child: false, injured_or_unwell: false, repeat_sighting: false });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const group = size > 1, adults = age !== "child";
  const flag = (key: keyof typeof flags, label: string) => <label className="check"><input type="checkbox" checked={flags[key]} onChange={event => setFlags(v => ({ ...v, [key]: event.target.checked }))} /> {label}</label>;

  async function save(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    if (!point) { setError("Set the location on the map first."); return; }
    if (!inDelhi(point)) { setError("That location is outside Delhi. Choose a spot in Delhi."); return; }
    setBusy(true);
    setError("");
    try {
      const saved = await request<Report>("/reports", {
        ...point, group_size: size, age_group: age, gender, cover_type: cover, ...flags,
        is_family: flags.is_family && group && adults, with_child: flags.with_child && group && adults,
      });
      onSaved(saved.report_id);
    } catch (failure) {
      setError(`The call may not be saved. Check the queue before trying again. ${failure instanceof Error ? failure.message : ""}`);
      setBusy(false);
    }
  }

  return <Sheet title="New rescue call" description="For a person or group sleeping outside. Do not record names or phone numbers." onClose={() => { if (!busy) onClose(); }}>
    <form className="call-form" onSubmit={event => void save(event)}>
      <Suspense fallback={<p role="status">Loading map…</p>}><LocationPicker value={point} onChange={p => { setPoint(p); setError(""); }} /></Suspense>
      <label>How many people?<select value={size} onChange={event => setSize(Number(event.target.value))}>{[1, 2, 3, 4].map(n => <option key={n}>{n}</option>)}</select></label>
      <small>One team carries 4 people. For a bigger group, add another call.</small>
      <label>{group ? "Age of the oldest person" : "Age"}<select required value={age} onChange={event => setAge(event.target.value)}><option value="" disabled>Choose</option><option value="adult">Adult</option><option value="elderly">Elderly</option><option value="child">{group ? "Children only, no adult" : "Child"}</option></select></label>
      <label>{group ? "Who is in the group?" : "Gender"}<select required value={gender} onChange={event => setGender(event.target.value)}><option value="" disabled>Choose</option><option value="female">{group ? "Women or girls only" : "Female"}</option><option value="male">{group ? "Includes a man or boy" : "Male"}</option><option value="other">Other</option><option value="unknown">Not known</option></select></label>
      <label>Where are they sleeping?<select required value={cover} onChange={event => setCover(event.target.value)}><option value="" disabled>Choose</option><option value="open">In the open</option><option value="partial">Partly covered, such as under a flyover</option><option value="enclosed">Inside a building or station</option></select></label>
      <fieldset><legend>Tick all that apply</legend>
        {flag("injured_or_unwell", "Someone is injured or unwell")}
        {group && adults && flag("with_child", "There is a child with them")}
        {group && adults && flag("is_family", "They are a family")}
        {flag("repeat_sighting", "Seen here before")}
      </fieldset>
      {flags.injured_or_unwell && <Notice tone="critical">If it is life-threatening, call an ambulance on <a href="tel:112">112</a> first.</Notice>}
      {error && <Notice tone="critical" role="alert">{error}</Notice>}
      {synthetic ? <p>The training workspace cannot save calls.</p> : <Button type="submit" variant="dispatch" disabled={busy}>{busy ? "Saving…" : "Add to rescue queue"}</Button>}
    </form>
  </Sheet>;
}
