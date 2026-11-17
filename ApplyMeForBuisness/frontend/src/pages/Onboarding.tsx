import { useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, Building2, CheckCircle2 } from "lucide-react";
import { ApiError, isSchemaMissing, me, onboard } from "../lib/api";
import type { OnboardingResult } from "../types";
import SchemaNotice from "../components/SchemaNotice";

const empty = {
  company_name: "",
  legal_name: "",
  vat_number: "",
  website: "",
  work_email: "",
  contact_name: "",
};

export default function Onboarding() {
  const navigate = useNavigate();
  const [form, setForm] = useState(empty);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<OnboardingResult | null>(null);
  const [checking, setChecking] = useState(true);
  const [schemaMissing, setSchemaMissing] = useState(false);

  useEffect(() => {
    let active = true;
    void me()
      .then(() => {
        if (active) navigate("/dashboard", { replace: true });
      })
      .catch((cause: unknown) => {
        if (!active) return;
        if (isSchemaMissing(cause)) {
          setSchemaMissing(true);
          return;
        }
        if (!(cause instanceof ApiError && cause.status === 404)) {
          setError(cause instanceof Error ? cause.message : "Controllo account non riuscito.");
        }
      })
      .finally(() => {
        if (active) setChecking(false);
      });
    return () => {
      active = false;
    };
  }, [navigate]);

  function update(key: keyof typeof form, value: string) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setBusy(true);
    try {
      setResult(
        await onboard({
          company_name: form.company_name,
          legal_name: form.legal_name || undefined,
          vat_number: form.vat_number || undefined,
          website: form.website || undefined,
          work_email: form.work_email,
          contact_name: form.contact_name,
        }),
      );
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Invio non riuscito.");
    } finally {
      setBusy(false);
    }
  }

  if (checking) {
    return <div className="page-loading">Controllo account…</div>;
  }

  if (schemaMissing) return <SchemaNotice />;

  if (result) {
    return (
      <section className="narrow-page">
        <div className="success-card">
          <CheckCircle2 size={32} />
          <p className="eyebrow">Richiesta registrata</p>
          <h1>Ora tocca all’admin.</h1>
          <p className="prose">{result.message}</p>
          <div className={`notice notice-${result.admin_notification}`}>
            <strong>Notifica admin: {result.admin_notification}</strong>
            <span>
              {result.admin_notification === "sent"
                ? "L’email di verifica è stata inviata."
                : "La richiesta è nella coda admin; nessun invio viene simulato."}
            </span>
          </div>
          <button type="button" className="button" onClick={() => navigate("/dashboard")}>
            Vai alla dashboard <ArrowRight size={16} />
          </button>
        </div>
      </section>
    );
  }

  return (
    <section className="narrow-page">
      <div className="page-heading">
        <p className="eyebrow">Passaggio 1 di 2</p>
        <h1>Presenta l’azienda.</h1>
        <p>
          Questi dati servono all’admin per verificare che l’account appartenga
          davvero a un’azienda. Non sono ancora visibili ai candidati.
        </p>
      </div>
      <form onSubmit={submit} className="panel form-stack">
        <div className="panel-title"><Building2 size={18} /><span>Dati aziendali</span></div>
        <div className="form-row">
          <label>
            Ragione sociale *
            <input required value={form.company_name} onChange={(event) => update("company_name", event.target.value)} placeholder="Acme Srl" />
          </label>
          <label>
            Insegna / nome commerciale
            <input value={form.legal_name} onChange={(event) => update("legal_name", event.target.value)} placeholder="Acme" />
          </label>
        </div>
        <div className="form-row">
          <label>
            Partita IVA
            <input value={form.vat_number} onChange={(event) => update("vat_number", event.target.value)} placeholder="IT12345678901" />
          </label>
          <label>
            Sito web
            <input value={form.website} onChange={(event) => update("website", event.target.value)} placeholder="acme.it" />
          </label>
        </div>
        <div className="form-row">
          <label>
            Referente *
            <input required value={form.contact_name} onChange={(event) => update("contact_name", event.target.value)} placeholder="Ada Rossi" />
          </label>
          <label>
            Email aziendale del referente *
            <input type="email" required value={form.work_email} onChange={(event) => update("work_email", event.target.value)} placeholder="ada@acme.it" />
          </label>
        </div>
        {error ? <p className="form-error">{error}</p> : null}
        <div className="form-actions">
          <button type="submit" className="button" disabled={busy}>
            {busy ? "Invio…" : "Invia richiesta di verifica"} <ArrowRight size={16} />
          </button>
          <span className="quiet">L’accesso al matching resta bloccato fino all’approvazione.</span>
        </div>
      </form>
    </section>
  );
}
