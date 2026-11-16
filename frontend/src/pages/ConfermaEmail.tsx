import { useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { AuthFrame } from "../components/AuthFrame";
import { Button } from "../components/Button";
import { Note } from "../components/Note";
import { resendConfirmationRequest } from "../lib/authClient";
import { readPendingSignup } from "../lib/pendingSignup";

export default function ConfermaEmail() {
  const location = useLocation();
  const state = location.state as {
    email?: string;
    message?: string;
    emailSent?: boolean;
  } | null;
  const pending = readPendingSignup();
  const email = state?.email || pending?.email || "";
  const emailSent = state?.emailSent ?? pending?.emailSent ?? true;
  const [status, setStatus] = useState<"idle" | "sending" | "sent">("idle");
  const [error, setError] = useState<string | null>(null);

  async function resend() {
    if (!email) return;
    setError(null);
    setStatus("sending");
    try {
      await resendConfirmationRequest(
        email,
        pending && pending.email === email.toLowerCase() ? pending.pendingToken : undefined,
      );
      setStatus("sent");
    } catch (cause) {
      setStatus("idle");
      setError(cause instanceof Error ? cause.message : "Invio non riuscito.");
    }
  }

  return (
    <AuthFrame
      eyebrow="Conferma email"
      title={emailSent ? "Controlla la posta." : "Account in attesa."}
      description={
        emailSent
          ? "L’account esiste, ma non è ancora attivo: apri il link di conferma che ti abbiamo inviato."
          : "L’account esiste, ma non è ancora attivo. L’invio email è temporaneamente sospeso: richiedi il link qui sotto."
      }
      footer={
        <>
          Hai già confermato?{" "}
          <Link to="/accedi" className="font-semibold text-pop underline underline-offset-4">
            Accedi
          </Link>
        </>
      }
    >
      <div className="space-y-4">
        {email ? (
          <p className="text-sm leading-relaxed text-ink-soft">
            {emailSent ? (
              <>
                Link inviato a <strong className="font-semibold text-ink">{email}</strong>. Se non
                lo trovi, controlla anche lo spam.
              </>
            ) : (
              <>
                Account creato per <strong className="font-semibold text-ink">{email}</strong>, ma
                l’invio email è temporaneamente sospeso. Richiedi il link qui sotto.
              </>
            )}
          </p>
        ) : (
          <p className="text-sm leading-relaxed text-ink-soft">
            Torna alla registrazione per richiedere un nuovo link.
          </p>
        )}

        {state?.message ? (
          <Note tone="info" title="Conferma in sospeso">
            {state.message}
          </Note>
        ) : null}

        {email ? (
          <Button
            type="button"
            variant="secondary"
            className="w-full"
            onClick={() => void resend()}
            disabled={status === "sending"}
          >
            {status === "sending" ? "Invio in corso…" : "Invia di nuovo il link"}
          </Button>
        ) : (
          <Link
            to="/iscriviti"
            className="inline-flex h-10 w-full items-center justify-center rounded-lg bg-pop px-4 text-sm font-semibold text-white"
          >
            Torna alla registrazione
          </Link>
        )}

        {status === "sent" ? (
          <Note tone="success" title="Richiesta inviata">
            Se l’account è ancora in attesa, riceverai un nuovo link di conferma.
          </Note>
        ) : null}
        {error ? (
          <Note tone="error" title="Invio non riuscito">
            {error}
          </Note>
        ) : null}
      </div>
    </AuthFrame>
  );
}
