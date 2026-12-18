import { fetchAuthSession, signOut } from "aws-amplify/auth";
import { Hub } from "aws-amplify/utils";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

export type Role = "operator" | "ngo" | "coordinator" | "field_team";
type Session = { subject: string; roles: Role[] };
type StaffAuth = { session: Session | null; loading: boolean; refresh: () => Promise<Session | null>; logout: () => Promise<void> };

export const trainingMode = import.meta.env.VITE_USE_MOCK === "true";
export const staffConfigured = Boolean(import.meta.env.VITE_USER_POOL_ID && import.meta.env.VITE_USER_POOL_CLIENT_ID);
const StaffContext = createContext<StaffAuth | null>(null);
const roles: Role[] = ["operator", "ngo", "coordinator", "field_team"];

async function readSession(): Promise<Session | null> {
  if (!staffConfigured || trainingMode) return null;
  const token = (await fetchAuthSession()).tokens?.idToken;
  const subject = token?.payload.sub;
  if (typeof subject !== "string") return null;
  const claim = token?.payload["cognito:groups"];
  const groups = Array.isArray(claim) ? claim : [];
  return { subject, roles: roles.filter(role => groups.includes(role) || (role === "ngo" && groups.includes("ngo_viewer"))) };
}

export function StaffProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null);
  const [loading, setLoading] = useState(!trainingMode && staffConfigured);

  async function refresh() {
    try {
      const current = await readSession();
      setSession(current);
      return current;
    } catch {
      setSession(null);
      return null;
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void refresh();
    return Hub.listen("auth", ({ payload }) => {
      if (payload.event === "signedOut" || payload.event === "tokenRefresh_failure") setSession(null);
      if (payload.event === "signedIn" || payload.event === "tokenRefresh") void refresh();
    });
  }, []);

  async function logout() {
    await signOut();
    setSession(null);
  }

  return <StaffContext.Provider value={{ session, loading, refresh, logout }}>{children}</StaffContext.Provider>;
}

export function useStaff() {
  const staff = useContext(StaffContext);
  if (!staff) throw new Error("StaffProvider is required");
  return staff;
}

export async function staffToken() {
  const token = (await fetchAuthSession()).tokens?.idToken?.toString();
  if (!token) throw new Error("Sign in to continue.");
  return token;
}
