import { useCallback, useEffect, useState } from "react";
import { Check, CircleAlert, Mail, ShieldCheck, X } from "lucide-react";
import { ApiError, adminCompanies, decideCompany, isSchemaMissing } from "../lib/api";
import { safeExternalUrl } from "../lib/safety";
import type { AdminCompany } from "../types";
import SchemaNotice from "../components/SchemaNotice";
import StatusBadge from "../components/StatusBadge";

const FILTERS = [
  { value: "pending", label: "In attesa" },
  { value: "verified", label: "Verificate" },
  { value: "rejected", label: "Rifiutate" },
  { value: "", label: "Tutte" },
];

export default function Admin() {
  const [companies, setCompanies] = useState<AdminCompany[]>([]);
  const [filter, setFilter] = useState("pending");
  const [reasons, setReasons] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [forbidden, setForbidden] = useState(false);
  const [schemaMissing, setSchemaMissing] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setCompanies(await adminCompanies(filter || undefined));
      setForbidden(false);
    } catch (cause) {
      if (isSchemaMissing(cause)) {
        setSchemaMissing(true);
      } else if (cause instanceof ApiError && cause.status === 403) {
        setForbidden(true);
      } else {
        setError(cause instanceof Error ? cause.message : "Caricamento non riuscito.");
      }
    } finally {
      setLoading(false);
    }
  }, [filter]);

  useEffect(() => {
    void load();
  }, [load]);

  async function decide(id: string, action: "approve" | "reject") {
    setBusy(id);
    setError(null);
    try {
      await decideCompany(id, action, reasons[id]);
      await load();
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Operazione non riuscita.");
    } finally {
      setBusy(null);
    }
  }

  if (schemaMissing) return <SchemaNotice />;

  if (forbidden) {
    return (
      <div className="empty-state">
        <ShieldCheck size={30} />
        <h2>Area riservata all’admin.</h2>
        <p>Il tuo account non è nell’allowlist `BUSINESS_ADMIN_EMAILS`.</p>
      </div>
    );
  }

  return (
    <>
      <section className="dashboard-head">
        <div>
          <p className="eyebrow">Controllo accessi</p>
          <h1>Verifica aziende</h1>
          <p className="quiet">Approva solo dopo aver controllato ragione sociale, referente e presenza web.</p>
        </div>
        <div className="head-actions">
          <span className="admin-mark"><Mail size={14} /> coda admin</span>
        </div>
      </section>

      <div className="filter-row">
        {FILTERS.map((item) => (
          <button key={item.value} type="button" className={`filter-chip ${filter === item.value ? "active" : ""}`} onClick={() => setFilter(item.value)}>
            {item.label}
          </button>
        ))}
      </div>

      {error ? <div className="notice notice-error">{error}</div> : null}
      {loading ? <div className="page-loading">Caricamento richieste…</div> : null}
      {!loading && !companies.length ? (
        <div className="empty-state compact">
          <CircleAlert size={22} />
          <h3>Nessuna richiesta in questa vista.</h3>
          <p>Le nuove registrazioni compaiono qui e generano una notifica email.</p>
        </div>
      ) : null}

      <div className="admin-list">
        {companies.map((company) => (
          <article key={company.id} className="admin-card">
            <div className="admin-card-head">
              <div>
                <div className="admin-title-line">
                  <h2>{company.company_name}</h2>
                  <StatusBadge status={company.status} />
                </div>
                <p className="quiet">
                  {company.legal_name || "Nessuna insegna"} · P.IVA {company.vat_number || "non indicata"}
                </p>
              </div>
              <span className="admin-date">
                {company.created_at ? new Date(company.created_at).toLocaleDateString("it-IT") : "—"}
              </span>
            </div>
            <div className="admin-meta">
              <span><b>Referente</b>{company.contact_name}</span>
              <span><b>Email</b>{company.work_email}</span>
              <span>
                <b>Sito</b>
                {safeExternalUrl(company.website) ? (
                  <a
                    href={safeExternalUrl(company.website) ?? undefined}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    {company.website}
                  </a>
                ) : (
                  "non indicato"
                )}
              </span>
              <span><b>Bozze</b>{company.jobs_count}</span>
            </div>
            {company.status === "pending" ? (
              <div className="admin-actions">
                <input
                  value={reasons[company.id] ?? ""}
                  onChange={(event) => setReasons((current) => ({ ...current, [company.id]: event.target.value }))}
                  placeholder="Nota di verifica (obbligatoria per rifiutare)"
                  aria-label={`Nota per ${company.company_name}`}
                />
                <button type="button" className="button button-small" disabled={busy === company.id} onClick={() => void decide(company.id, "approve")}>
                  <Check size={14} /> Approva
                </button>
                <button type="button" className="button button-small button-danger" disabled={busy === company.id} onClick={() => void decide(company.id, "reject")}>
                  <X size={14} /> Rifiuta
                </button>
              </div>
            ) : null}
            {company.status_reason ? <p className="admin-reason">Nota: {company.status_reason}</p> : null}
          </article>
        ))}
      </div>
    </>
  );
}
