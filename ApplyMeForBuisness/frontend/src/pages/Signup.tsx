import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, RefreshCw } from "lucide-react";
import { ApiError, captcha, signup } from "../lib/api";
import { PasswordInput } from "../components/PasswordInput";
import type { CaptchaChallenge } from "../types";

export default function Signup() {
  const [form, setForm] = useState({
    email: "",
    password: "",
    fullName: "",
    company: "",
    cookie: false,
    marketing: false,
    answer: "",
  });
  const [challenge, setChallenge] = useState<CaptchaChallenge | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState<{ email: string; sent: boolean; message: string } | null>(null);

  async function loadCaptcha() {
    try {
      setChallenge(await captcha());
      setForm((current) => ({ ...current, answer: "" }));
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "CAPTCHA non disponibile.");
    }
  }

  useEffect(() => {
    void loadCaptcha();
  }, []);

  function update(key: keyof typeof form, value: string | boolean) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!challenge) return;
    setError(null);
    setBusy(true);
    try {
      const result = await signup({
        email: form.email.trim(),
        password: form.password,
        fullName: `${form.fullName} · ${form.company}`.trim(),
        marketingConsent: form.marketing,
        cookieConsent: form.cookie,
        captchaToken: challenge.token,
        captchaAnswer: form.answer,
      });
      setPending({ email: result.email, sent: result.email_sent, message: result.message });
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Registrazione non riuscita.");
      void loadCaptcha();
    } finally {
      setBusy(false);
    }
  }

  if (pending) {
    return (
      <section className="auth-page auth-page-single">
        <div className="auth-card auth-card-wide">
          <p className="eyebrow">Un ultimo passaggio</p>
          <h1>Conferma la tua email.</h1>
          <p className="prose">
            {pending.sent
              ? `Abbiamo inviato un link a ${pending.email}.`
              : `L’account è stato creato, ma l’invio a ${pending.email} non è partito.`}
          </p>
          <p className="quiet">{pending.message}</p>
          <p className="prose">
            Dopo la conferma potrai inserire i dati dell’azienda. La richiesta
            arriverà all’admin di ApplyMe per la verifica manuale.
          </p>
          <Link to="/accedi" className="button">Torna all’accesso <ArrowRight size={16} /></Link>
        </div>
      </section>
    );
  }

  return (
    <section className="auth-page">
      <div className="auth-aside">
        <p className="eyebrow">Accesso business</p>
        <h1>Prima verifichiamo l’azienda. Poi i candidati.</h1>
        <p>
          Ogni nuova azienda genera una richiesta per l’admin. Fino alla verifica
          non è possibile creare annunci né avviare matching.
        </p>
        <ol className="aside-steps">
          <li><b>01</b> Crea l’account con email aziendale.</li>
          <li><b>02</b> Inserisci ragione sociale e referente.</li>
          <li><b>03</b> Attendi l’approvazione dell’admin.</li>
        </ol>
      </div>
      <div className="auth-card">
        <p className="eyebrow">Nuovo account</p>
        <h2>Richiedi accesso</h2>
        <form onSubmit={submit} className="form-stack">
          <div className="form-row">
            <label>
              Nome e cognome
              <input required value={form.fullName} onChange={(event) => update("fullName", event.target.value)} placeholder="Ada Rossi" />
            </label>
            <label>
              Azienda
              <input required value={form.company} onChange={(event) => update("company", event.target.value)} placeholder="Acme Srl" />
            </label>
          </div>
          <label>
            Email aziendale
            <input type="email" required value={form.email} onChange={(event) => update("email", event.target.value)} placeholder="ada@acme.it" />
          </label>
          <label>
            Password
            <PasswordInput minLength={8} autoComplete="new-password" required value={form.password} onChange={(event) => update("password", event.target.value)} placeholder="Almeno 8 caratteri" />
          </label>
          <div className="captcha-box">
            <div>
              <span className="eyebrow">Verifica umana</span>
              <strong>{challenge?.question ?? "Caricamento…"}</strong>
            </div>
            <input
              required
              value={form.answer}
              onChange={(event) => update("answer", event.target.value)}
              placeholder="Risposta"
              aria-label="Risposta CAPTCHA"
            />
            <button type="button" className="icon-button" onClick={() => void loadCaptcha()} aria-label="Nuovo CAPTCHA">
              <RefreshCw size={15} />
            </button>
          </div>
          <label className="check-line">
            <input type="checkbox" checked={form.cookie} onChange={(event) => update("cookie", event.target.checked)} required />
            <span>Accetto i cookie necessari e l’informativa privacy.</span>
          </label>
          <label className="check-line">
            <input type="checkbox" checked={form.marketing} onChange={(event) => update("marketing", event.target.checked)} />
            <span>Vorrei ricevere aggiornamenti (facoltativo).</span>
          </label>
          {error ? <p className="form-error">{error}</p> : null}
          <button type="submit" className="button button-full" disabled={busy || !challenge}>
            {busy ? "Invio…" : "Crea account"} <ArrowRight size={16} />
          </button>
        </form>
        <p className="auth-switch">
          Hai già un account? <Link to="/accedi">Accedi</Link>
        </p>
      </div>
    </section>
  );
}
