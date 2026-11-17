import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, LoaderCircle } from "lucide-react";
import { ApiError, confirm } from "../lib/api";
import { useAuth } from "../lib/auth";

export default function Confirm() {
  const { acceptSession } = useAuth();
  const navigate = useNavigate();
  const started = useRef(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    const query = new URLSearchParams(window.location.search);
    const hash = new URLSearchParams(window.location.hash.replace(/^#/, ""));
    const tokenHash = query.get("token_hash") || hash.get("token_hash") || undefined;
    const accessToken = hash.get("access_token") || query.get("access_token") || undefined;
    const refreshToken = hash.get("refresh_token") || query.get("refresh_token") || undefined;
    const pendingToken = query.get("pending") || undefined;
    const expiresAt = Number(hash.get("expires_at") || query.get("expires_at") || 0) || undefined;

    if (!tokenHash && !(accessToken && refreshToken)) {
      setError("Il link non contiene un token di conferma valido.");
      return;
    }

    void confirm({ tokenHash, accessToken, refreshToken, pendingToken, expiresAt })
      .then((session) => {
        acceptSession(session);
        navigate("/dashboard", { replace: true });
      })
      .catch((cause: unknown) => {
        setError(cause instanceof ApiError ? cause.message : "Conferma non riuscita.");
      });
  }, [acceptSession, navigate]);

  return (
    <section className="auth-page auth-page-single">
      <div className="auth-card auth-card-wide center-card">
        {error ? (
          <>
            <p className="eyebrow">Conferma non riuscita</p>
            <h1>Il link non è più valido.</h1>
            <p className="prose">{error}</p>
            <Link to="/accedi" className="button">Torna all’accesso <ArrowRight size={16} /></Link>
          </>
        ) : (
          <>
            <LoaderCircle className="spin" size={30} />
            <p className="eyebrow">Conferma in corso</p>
            <h1>Stiamo aprendo il tuo desk.</h1>
            <p className="prose">Verifichiamo il token e prepariamo la sessione business.</p>
          </>
        )}
      </div>
    </section>
  );
}
