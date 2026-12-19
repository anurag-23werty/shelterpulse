import { useSyncExternalStore } from "react";

// The open screen lives in the address (#/rescue/dispatch), so the browser's Back and Forward buttons move between screens.
const read = () => window.location.hash.replace(/^#\/?/, "");
const notify = () => window.dispatchEvent(new PopStateEvent("popstate", { state: window.history.state }));
const subscribe = (changed: () => void) => {
  window.addEventListener("popstate", changed);
  return () => window.removeEventListener("popstate", changed);
};

export const usePath = () => useSyncExternalStore(subscribe, read);

export function open(path: string, options: { panel?: boolean; replace?: boolean } = {}) {
  if (path === read()) return;
  window.history[options.replace ? "replaceState" : "pushState"]({ panel: Boolean(options.panel) }, "", `#/${path}`);
  notify();
}

// Closing a panel undoes the step that opened it, so Back never reopens it. `parent` covers a panel opened from a link.
let closing = false;
window.addEventListener("popstate", () => { closing = false; });
export function closePanel(parent: string) {
  if (closing) return;
  if (!window.history.state?.panel) { open(parent, { replace: true }); return; }
  closing = true;
  window.history.back();
}
