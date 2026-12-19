import { create } from "zustand";
import { closePanel, open, usePath } from "../navigation";

export const rescuePages = {
  overview: "Overview", queue: "Rescue queue", dispatch: "Dispatch", shelters: "Shelters",
  teams: "Field teams", simulation: "Simulation", audit: "Audit log",
} as const;
type Slug = keyof typeof rescuePages;
export type RescuePage = (typeof rescuePages)[Slug];
type Severity = "all" | "critical" | "high";

interface FilterState {
  search: string;
  severity: Severity;
  searchCases: (search: string) => void;
  filterSeverity: (severity: Severity) => void;
}

export const useFilters = create<FilterState>(set => ({
  search: "",
  severity: "all",
  searchCases: search => set({ search }),
  filterSeverity: severity => set({ severity }),
}));

const slugs = Object.keys(rescuePages) as Slug[];
const pathTo = (page: RescuePage) => `rescue/${slugs.find(slug => rescuePages[slug] === page)}`;

// Addresses: rescue/<page>, rescue/<page>/new for the new call form, rescue/<page>/case/<id> for an open case.
export function useRescueRoute() {
  const [, slug = "", panel, id] = usePath().split("/");
  const page: RescuePage = rescuePages[slugs.find(item => item === slug) ?? "overview"];
  const base = pathTo(page);
  return {
    page,
    adding: panel === "new",
    selectedCase: panel === "case" && id ? id : null,
    navigate: (next: RescuePage) => open(pathTo(next)),
    startCall: () => open(`${base}/new`, { panel: true }),
    selectCase: (report: string) => open(`${base}/case/${report}`, { panel: true }),
    showSaved: (report: string) => {
      open(pathTo("Rescue queue"), { replace: true });
      open(`${pathTo("Rescue queue")}/case/${report}`, { panel: true });
    },
    closePanel: () => closePanel(base),
  };
}
