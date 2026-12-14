import { useState } from "react";
import { useLocation } from "react-router-dom";
import { toast } from "@/components/ui/sonner";
import { Button } from "@/components/ui/button";
import { apiRequest } from "@/lib/api";

// Pages anyone can open without a verified account: invitations, RSVPs and
// the public policy pages. Everything else waits for the email link.
const PUBLIC_PREFIXES = ["/rsvp", "/invite", "/invitation", "/privacy", "/terms", "/support", "/pricing", "/sso"];

export const isPublicPath = (pathname = "") =>
  PUBLIC_PREFIXES.some((prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`));

// Only an explicit false gates: older accounts, invited relatives and
// Google/Apple sign-ins have no value or true.
export const needsEmailVerification = (session) =>
  Boolean(session?.token) && session?.user?.email_verified === false;

export const VerifyEmailScreen = ({ session, onSessionRefresh, onLogout }) => {
  const [sending, setSending] = useState(false);
  const [checking, setChecking] = useState(false);

  const resend = async () => {
    setSending(true);
    try {
      await apiRequest("/auth/verify/resend", { method: "POST", token: session.token, data: {} });
      toast.success("We sent a new link. Check your inbox and spam folder.");
    } catch {
      toast.error("Couldn't send the link. Please try again in a minute.");
    }
    setSending(false);
  };

  const checkAgain = async () => {
    setChecking(true);
    try {
      const payload = await apiRequest("/auth/me", { token: session.token });
      onSessionRefresh({ ...payload, token: payload.token || session.token });
      if (payload?.user?.email_verified === false) {
        toast("Not verified yet. Open the link in the email we sent, then try again.");
      }
    } catch {
      toast.error("Couldn't check right now. Please try again.");
    }
    setChecking(false);
  };

  return (
    <main className="app-canvas flex min-h-screen items-center justify-center px-5" data-testid="verify-email-screen">
      <div className="mx-auto w-full max-w-md text-center">
        <p className="eyebrow-text">Kindred</p>
        <h1 className="mt-3 font-display text-4xl text-foreground">Check your email</h1>
        <p className="mt-4 text-muted-foreground">
          We sent a link to <strong className="text-foreground">{session?.user?.email}</strong>.
          Open it and tap <strong>Verify my email</strong> to finish setting up. The link works for 48 hours.
        </p>
        <div className="mt-8 grid gap-3">
          <Button className="min-h-14 rounded-2xl text-base" disabled={checking} onClick={checkAgain} data-testid="verify-check">
            {checking ? "Checking…" : "I've verified my email"}
          </Button>
          <Button className="min-h-14 rounded-2xl text-base" disabled={sending} onClick={resend} variant="outline" data-testid="verify-resend">
            {sending ? "Sending…" : "Send a new link"}
          </Button>
          <button className="mt-2 text-sm text-muted-foreground hover:underline" onClick={onLogout} type="button">
            Use a different account
          </button>
        </div>
      </div>
    </main>
  );
};

export const VerifyEmailGate = ({ session, onSessionRefresh, onLogout, children }) => {
  const location = useLocation();
  if (needsEmailVerification(session) && !isPublicPath(location.pathname)) {
    return <VerifyEmailScreen onLogout={onLogout} onSessionRefresh={onSessionRefresh} session={session} />;
  }
  return children;
};
