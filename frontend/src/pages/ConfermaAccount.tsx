import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { AuthFrame } from "../components/AuthFrame";
import { Button } from "../components/Button";
import { Note } from "../components/Note";
import {
  AuthApiError,
  confirmRequest,
  resendConfirmationRequest,
} from "../lib/authClient";
import { readPendingSignup, clearPendingSignup } from "../lib/pendingSignup";
import { saveSession } from "../lib/session";

function providerMessage(errorCode: string, description: string | null): string {
  if (errorCode === "otp_expired" || errorCode === "access_denied") {
    return "Il link di conferma è scaduto o è già stato usato. Richiedi un nuovo invio.";
  }
  return description?.replace(/\+/g, " ") || "Il link di conferma non è valido.";
}

export default function ConfermaAccount() {
  const location = useLocation();
  const navigate = useNavigate();
  const attempted = useRef(false);
  const [error, setError] = useState<string | null>(null);
  const [email, setEmail] = useState("");
  const [resendState, setResendState] = useState<"idle" | "sending" | "sent">("idle");
  const [resendError, setResendError] = useState<string | null>(null);

  useEffect(() => {
    if (attempted.current) return;
    attempted.current = true;

    const params = new URLSearchParams(location.search);
    const hash = new URLSearchParams(location.hash.replace(/^#/, ""));
    const pending = readPendingSignup();
    const pendingToken = params.get("pending") || pending?.pendingToken || undefined;
    const redirectEmail = params.get("email") || pending?.email || "";
    setEmail(redirectEmail);

    const providerError =
      params.get("error_code") ||
      params.get("error") ||
      hash.get("error_code") ||
      hash.get("error");
    if (providerError) {
      setError(
        providerMessage(
          providerError,
          params.get("error_description") || hash.get("error_description"),
        ),
      );
      return;
    }

    const tokenHash =
      params.get("token_hash") || params.get("token") || undefined;
    const accessToken = hash.get("access_token") || params.get("access_token") || undefined;
    const refreshToken = hash.get("refresh_token") || params.get("refresh_token") || undefined;
    if (!tokenHash && !accessToken) {
      navigate("/conferma-email", { replace: true });
      return;
    }

    const expiresAt = Number(hash.get("expires_at") || params.get("expires_at") || 0);
    const expiresIn = Number(hash.get("expires_in") || params.get("expires_in") || 0);
    const type = (params.get("type") || hash.get("type")) === "email" ? "email" : "signup";

    confirmRequest({
      pendingToken,
      tokenHash,
      type,
      accessToken,
      refreshToken,
      expiresAt: expiresAt > 0 ? expiresAt : undefined,
      expiresIn: expiresIn > 0 ? expiresIn : undefined,
    })
      .then((session) => {
        saveSession(session);
        clearPendingSignup();
        sessionStorage.removeItem("applyme:onboarding-skipped");
        navigate("/profilo", { replace: true });
      })
      .catch((cause) => {
        const message =
          cause instanceof AuthApiError || cause instanceof Error
            ? cause.message
            : "Conferma non riuscita.";
        setError(message);
      });
  }, [location, navigate]);

  async function resend() {
    if (!email) return;
    setResendError(null);
    setResendState("sending");
    const pending = readPendingSignup();
    try {
      await resendConfirmationRequest(
        email,
        pending && pending.email === email.toLowerCase() ? pending.pendingToken : undefined,
      );
      setResendState("sent");
    } catch (cause) {
      setResendState("idle");
      setResendError(cause instanceof Error ? cause.message : "Invio non riuscito.");
    }
  }

  return (
    <AuthFrame
      eyebrow="Conferma email"
      title={error ? "Link non valido." : "Conferma in corso."}
      description={
        error
          ? "Non abbiamo potuto attivare l’account con questo link. Puoi richiederne uno nuovo."
          : "Stiamo verificando il link e attivando il tuo account. Ancora un istante."
      }
      footer={
        <>
          <Link to="/accedi" className="font-semibold text-pop underline underline-offset-4">
            Vai all’accesso
          </Link>
        </>
      }
    >
      <div className="space-y-4">
        {!error ? (
          <p className="text-sm leading-relaxed text-ink-soft">Verifica in corso…</p>
        ) : (
          <>
            <Note tone="error" title="Conferma non riuscita">
              {error}
            </Note>
            {email ? (
              <Button
                type="button"
                variant="secondary"
                className="w-full"
                onClick={() => void resend()}
                disabled={resendState === "sending"}
              >
                {resendState === "sending" ? "Invio in corso…" : "Richiedi un nuovo link"}
              </Button>
            ) : (
              <Link
                to="/iscriviti"
                className="inline-flex h-10 w-full items-center justify-center rounded-lg bg-pop px-4 text-sm font-semibold text-white"
              >
                Torna alla registrazione
              </Link>
            )}
            {resendState === "sent" ? (
              <Note tone="success" title="Richiesta inviata">
                Se l’account è ancora in attesa, riceverai un nuovo link di conferma.
              </Note>
            ) : null}
            {resendError ? (
              <Note tone="error" title="Invio non riuscito">
                {resendError}
              </Note>
            ) : null}
          </>
        )}
      </div>
    </AuthFrame>
  );
}
