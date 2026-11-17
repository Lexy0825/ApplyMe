import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, Building2, CircleAlert, Plus, ShieldCheck } from "lucide-react";
import { ApiError, isSchemaMissing, listJobs, me } from "../lib/api";
import type { CompanyAccount, JobDraft } from "../types";
import SchemaNotice from "../components/SchemaNotice";
import StatusBadge from "../components/StatusBadge";

function date(value?: string | null): string {
  if (!value) return "—";
  return new Intl.DateTimeFormat("it-IT", { day: "2-digit", month: "short", year: "numeric" }).format(new Date(value));
}

export default function Dashboard() {
  const navigate = useNavigate();
  const [account, setAccount] = useState<CompanyAccount | null>(null);
  const [jobs, setJobs] = useState<JobDraft[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [schemaMissing, setSchemaMissing] = useState(false);

  useEffect(() => {
    let active = true;
    void me()
      .then(async (next) => {
        if (!active) return;
        setAccount(next);
        if (next.status === "verified") {
          const drafts = await listJobs();
          if (active) setJobs(drafts);
        }
      })
      .catch((cause: unknown) => {
        if (!active) return;
        if (isSchemaMissing(cause)) {
          setSchemaMissing(true);
          return;
        }
        if (cause instanceof ApiError && cause.status === 404) {
          navigate("/onboarding", { replace: true });
          return;
        }
        setError(cause instanceof Error ? cause.message : "Caricamento non riuscito.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [navigate]);

  if (loading) return <div className="page-loading">Caricamento desk…</div>;
  if (schemaMissing) return <SchemaNotice />;
  if (error) {
    return (
      <div className="empty-state">
        <CircleAlert size={28} />
        <h2>Non riusciamo a caricare il desk.</h2>
        <p>{error}</p>
      </div>
    );
  }
  if (!account) return null;

  return (
    <>
      <section className="dashboard-head">
        <div>
          <p className="eyebrow">Company desk</p>
          <h1>{account.company_name}</h1>
          <p className="quiet">
            <Building2 size={14} /> {account.contact_name} · {account.work_email}
          </p>
        </div>
        <div className="head-actions">
          <StatusBadge status={account.status} />
          {account.status === "verified" ? (
            <Link to="/annunci/nuovo" className="button"><Plus size={16} /> Nuovo annuncio</Link>
          ) : null}
        </div>
      </section>

      {account.status !== "verified" ? (
        <section className="verification-panel">
          <div className="verification-icon"><ShieldCheck size={26} /></div>
          <div>
            <p className="eyebrow">Accesso in attesa</p>
            <h2>
              {account.status === "rejected" ? "Verifica non approvata." : "Stiamo verificando l’azienda."}
            </h2>
            <p>
              {account.status === "rejected"
                ? account.status_reason || "L’admin non ha approvato i dati aziendali."
                : "L’admin ha ricevuto la richiesta. Bozze e matching si sbloccano appena l’account è verificato."}
            </p>
          </div>
        </section>
      ) : (
        <>
          <section className="metric-row">
            <div className="metric">
              <span>Bozze annuncio</span>
              <strong>{jobs.length}</strong>
              <small>nel workspace</small>
            </div>
            <div className="metric">
              <span>Shortlist</span>
              <strong>{jobs.filter((job) => job.status === "matched").length}</strong>
              <small>con matching completato</small>
            </div>
            <div className="metric metric-wide">
              <span>Metodo</span>
              <strong className="metric-text">Indici → filtri → score</strong>
              <small>nessuna scansione completa del database</small>
            </div>
          </section>

          <section className="panel">
            <div className="panel-title">
              <span>Le tue bozze</span>
              <Link to="/annunci/nuovo" className="text-link">Aggiungi <ArrowRight size={14} /></Link>
            </div>
            {jobs.length === 0 ? (
              <div className="empty-state compact">
                <h3>Nessun annuncio, per ora.</h3>
                <p>Scrivi la prima bozza: il sistema estrae i requisiti e li rende modificabili prima del matching.</p>
                <Link to="/annunci/nuovo" className="button button-small">Crea bozza</Link>
              </div>
            ) : (
              <div className="job-table">
                {jobs.map((job) => (
                  <Link key={job.id} to={`/annunci/${job.id}`} className="job-row">
                    <div className="job-row-main">
                      <span className="job-index">{String(job.id).slice(0, 4)}</span>
                      <div>
                        <strong>{job.title}</strong>
                        <span>{job.requirements.role_families.join(" · ") || "ruolo da definire"}</span>
                      </div>
                    </div>
                    <span className="job-date">{date(job.updated_at || job.created_at)}</span>
                    <StatusBadge status={job.status} />
                    <ArrowRight size={16} className="row-arrow" />
                  </Link>
                ))}
              </div>
            )}
          </section>

          <section className="pipeline-note">
            <p className="eyebrow">Come lavora il matching</p>
            <div className="pipeline-steps">
              <span><b>01</b> Profili con opt-in</span>
              <span><b>02</b> Filtri indicizzati</span>
              <span><b>03</b> Score deterministico</span>
            </div>
            <p className="quiet">
              I contatti non sono visibili: puoi chiedere al candidato di condividere i suoi dati.
            </p>
          </section>
        </>
      )}
    </>
  );
}
