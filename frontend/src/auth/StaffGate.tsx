import { confirmSignIn, signIn } from "aws-amplify/auth";
import { LockKeyhole } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Button, Notice } from "../components/ui/primitives";
import { staffConfigured, trainingMode, useStaff, type Role } from "./staff";

export function StaffGate({ roles, children }: { roles: Role[]; children: React.ReactNode }) {
  const { session, loading } = useStaff();
  if (trainingMode) return <>{children}</>;
  if (loading) return <main className="auth panel" role="status">Checking staff access…</main>;
  if (!session) return <StaffLogin />;
  if (!roles.some(role => session.roles.includes(role))) return <main className="auth panel">
    <h1>Access unavailable</h1><p>Your account has no role for this workspace.</p><StaffSignOut />
  </main>;
  return <>{children}</>;
}

export function StaffSignOut() {
  const { logout } = useStaff();
  const [error, setError] = useState(false);
  return <><Button variant="outline" onClick={() => { setError(false); void logout().catch(() => setError(true)); }}>Sign out</Button>
    {error && <p role="alert">Sign-out failed. Try again.</p>}</>;
}

export function StaffLogin({ openTraining }: { openTraining?: () => void }) {
  const { refresh } = useStaff();
  const [newPassword, setNewPassword] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (trainingMode) {
      openTraining?.();
      return;
    }
    if (!staffConfigured) return;
    const fields = new FormData(event.currentTarget);
    const password = String(fields.get("password") ?? "");
    setBusy(true);
    setMessage("");
    try {
      const result = newPassword ? await confirmSignIn({ challengeResponse: password }) :
        await signIn({ username: String(fields.get("email") ?? "").trim(), password });
      if (result.isSignedIn) {
        if (!await refresh()) setMessage("Your session could not be restored. Try signing in again.");
      } else if (result.nextStep.signInStep === "CONFIRM_SIGN_IN_WITH_NEW_PASSWORD_REQUIRED") {
        setNewPassword(true);
      } else {
        setMessage("This account needs an additional sign-in step. Contact your REFUAR administrator.");
      }
    } catch {
      setMessage(newPassword ? "Could not set the password. Check your organization’s password requirements." : "Sign-in failed. Check your credentials or contact your REFUAR administrator.");
    } finally {
      setBusy(false);
    }
  }

  return <main className="auth panel staff-auth">
    <span className="staff-auth-icon" aria-hidden="true"><LockKeyhole size={22} /></span>
    <h1>{newPassword ? "Set your staff password" : "Staff sign in"}</h1>
    <p>{newPassword ? "Choose a permanent password for your invited account." : "Use the account provided by your REFUAR administrator."}</p>
    {(trainingMode || staffConfigured) && <form onSubmit={event => void submit(event)}>
      <fieldset disabled={busy}>
      {!newPassword && <label>Email<input name="email" type="email" autoComplete={trainingMode ? "off" : "username"} defaultValue={trainingMode ? "coordinator@refuar.example" : ""} readOnly={trainingMode} required /></label>}
      <label>{newPassword ? "New password" : "Password"}<input key={String(newPassword)} name="password" type="password" autoComplete={trainingMode ? "off" : newPassword ? "new-password" : "current-password"} defaultValue={trainingMode ? "RefuarTraining" : ""} readOnly={trainingMode} required /></label>
      <Button type="submit" disabled={busy || (trainingMode && !openTraining)}>{newPassword ? "Set password and sign in" : "Sign in"}</Button>
      </fieldset>
      {message && <Notice role="alert" tone="critical">{message}</Notice>}
    </form>}
    {trainingMode && <Notice tone="info">The training credentials are prefilled. Sign in to open the workspace with synthetic data.</Notice>}
    {!trainingMode && !staffConfigured && <Notice tone="warning">Staff sign-in has not been configured for this deployment.</Notice>}
  </main>;
}
