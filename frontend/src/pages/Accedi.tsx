import { useState, type FormEvent } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { AuthFrame } from "../components/AuthFrame";
import { Button } from "../components/Button";
import { Field, inputClass } from "../components/Field";
import { PasswordInput } from "../components/PasswordInput";
import { Note } from "../components/Note";
import { useAuth } from "../lib/auth";
import { AuthApiError, resendConfirmationRequest } from "../lib/authClient";
import { readPendingSignup } from "../lib/pendingSignup";
import { safeInternalPath } from "../lib/safety";

export default function Accedi() {
  const { session, signIn } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const isCompany = new URLSearchParams(location.search).get("tipo") === "azienda";
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [needsConfirmation, setNeedsConfirmation] = useState(false);
  const [resendState, setResendState] = useState<"idle" | "sending" | "sent">("idle");
  const [resendError, setResendError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (session) return <Navigate to="/profilo" replace />;

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setNeedsConfirmation(false);
    setResendState("idle");
    setResendError(null);
    setSubmitting(true);
    try {
      await signIn(email.trim(), password);
      const state = location.state as { from?: { pathname?: string } } | null;
      navigate(safeInternalPath(state?.from?.pathname), { replace: true });
    } catch (cause) {
      if (cause instanceof AuthApiError && cause.code === "email_not_confirmed") {
        setNeedsConfirmation(true);
      } else {
        setError(cause instanceof Error ? cause.message : "Accesso non riuscito.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  async function resendConfirmation() {
    setResendError(null);
    setResendState("sending");
    const pending = readPendingSignup();
    try {
      await resendConfirmationRequest(
        email.trim(),
        pending && pending.email === email.trim().toLowerCase()
          ? pending.pendingToken
          : undefined,
      );
      setResendState("sent");
    } catch (cause) {
      setResendState("idle");
      setResendError(cause instanceof Error ? cause.message : "Invio non riuscito.");
    }
  }

  return (
    <AuthFrame
      eyebrow={isCompany ? "Area aziende" : "Accesso"}
      title={isCompany ? "Bentornata, azienda." : "Bentornato."}
      description={
        isCompany
          ? "Entra con l’account della tua azienda per cercare i profili che ti servono."
          : "Entra per riprendere la ricerca, le versioni del CV e le tue candidature."
      }
      footer={
        isCompany ? (
          <>
            Sei un candidato?{" "}
            <Link to="/accedi" className="font-semibold text-pop underline underline-offset-4">
              Accedi come candidato
            </Link>
          </>
        ) : (
          <>
            Non hai ancora un account?{" "}
            <Link to="/iscriviti" className="font-semibold text-pop underline underline-offset-4">
              Iscriviti
            </Link>
          </>
        )
      }
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <Field label="Email" htmlFor="login-email">
          <input
            id="login-email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            className={inputClass}
            placeholder="nome@email.it"
          />
        </Field>
        <Field label="Password" htmlFor="login-password">
          <PasswordInput
            id="login-password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            placeholder="La tua password"
          />
        </Field>
        {needsConfirmation ? (
          <Note tone="info" title="Conferma il tuo indirizzo email">
            <p>
              L’account esiste ma non è ancora attivo. Apri il link inviato a{" "}
              <strong className="font-semibold text-ink">{email.trim()}</strong>.
            </p>
            <button
              type="button"
              onClick={() => void resendConfirmation()}
              disabled={resendState === "sending"}
              className="mt-2 font-semibold text-pop underline underline-offset-4 disabled:opacity-50"
            >
              {resendState === "sending" ? "Invio in corso…" : "Invia di nuovo il link"}
            </button>
            {resendState === "sent" ? (
              <p className="mt-2 text-verified">
                Se l’account è in attesa, riceverai un nuovo link.
              </p>
            ) : null}
            {resendError ? <p className="mt-2 text-alert">{resendError}</p> : null}
          </Note>
        ) : null}
        {error ? (
          <Note tone="error" title="Accesso non riuscito">
            {error}
          </Note>
        ) : null}
        <Button type="submit" className="w-full" disabled={submitting || !email || !password}>
          {submitting ? "Accesso in corso…" : "Accedi"}
        </Button>
      </form>
    </AuthFrame>
  );
}
