import { create } from "zustand";

export type RescuePage = "Overview" | "Rescue queue" | "Dispatch" | "Shelters" | "Field teams" | "Simulation" | "Audit log";
type Severity = "all" | "critical" | "high";

interface WorkspaceState {
  page: RescuePage;
  search: string;
  severity: Severity;
  selectedCase: string | null;
  navigate: (page: RescuePage) => void;
  searchCases: (search: string) => void;
  filterSeverity: (severity: Severity) => void;
  selectCase: (selectedCase: string | null) => void;
}

export const useWorkspace = create<WorkspaceState>(set => ({
  page: "Overview",
  search: "",
  severity: "all",
  selectedCase: null,
  navigate: page => set({ page, selectedCase: null }),
  searchCases: search => set({ search }),
  filterSeverity: severity => set({ severity }),
  selectCase: selectedCase => set({ selectedCase }),
}));
