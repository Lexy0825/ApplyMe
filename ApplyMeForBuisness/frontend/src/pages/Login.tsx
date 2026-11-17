import { useState, type FormEvent } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { ArrowRight } from "lucide-react";
import { useAuth } from "../lib/auth";
import { ApiError } from "../lib/api";
import { safeInternalPath } from "../lib/safety";
import { PasswordInput } from "../components/PasswordInput";

export default function Login() {
  const { session, signIn } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (session) return <Navigate to="/dashboard" replace />;

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await signIn(email.trim(), password);
      const from = (location.state as { from?: string } | null)?.from;
      navigate(safeInternalPath(from), { replace: true });
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Accesso non riuscito.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="auth-page">
      <div className="auth-aside">
        <p className="eyebrow">Area riservata</p>
        <h1>Bentornato al desk.</h1>
        <p>
          Riprendi le bozze, controlla lo stato della verifica e riapri le
          shortlist già calcolate.
        </p>
        <div className="auth-quote">
          <span>“</span>
          La selezione è un filtro, non una scatola nera.
        </div>
      </div>
      <div className="auth-card">
        <p className="eyebrow">Accedi</p>
        <h2>Account aziendale</h2>
        <form onSubmit={submit} className="form-stack">
          <label>
            Email
            <input
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder="nome@azienda.it"
            />
          </label>
          <label>
            Password
            <PasswordInput
              autoComplete="current-password"
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="La tua password"
            />
          </label>
          {error ? <p className="form-error">{error}</p> : null}
          <button type="submit" className="button button-full" disabled={busy}>
            {busy ? "Accesso in corso…" : "Accedi"} <ArrowRight size={16} />
          </button>
        </form>
        <p className="auth-switch">
          Non hai un account? <Link to="/iscriviti">Richiedi accesso</Link>
        </p>
      </div>
    </section>
  );
}
