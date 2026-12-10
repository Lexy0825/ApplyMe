import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, ArrowRight, CircleAlert, LoaderCircle, Play, Save, Send, Sparkles } from "lucide-react";
import {
  ApiError,
  analyzeJob,
  getCandidates,
  getJob,
  getLatestRun,
  getRun,
  requestContact,
  startMatch,
  updateJob,
} from "../lib/api";
import type { JobDraft, JobRequirements, MatchCandidate, MatchRun, WorkMode } from "../types";
import StatusBadge from "../components/StatusBadge";
import QuestionnairePanel from "../components/QuestionnairePanel";

// A run that never advances must not turn into an endless poll loop.
const POLL_FIRST_DELAY_MS = 1400;
const POLL_MAX_DELAY_MS = 6000;
const POLL_MAX_ATTEMPTS = 25;

const MODES: { value: WorkMode; label: string }[] = [
  { value: "on-site", label: "In sede" },
  { value: "hybrid", label: "Ibrido" },
  { value: "remote", label: "Remoto" },
];

function csv(values: string[]): string {
  return values.join(", ");
}

function fromCsv(value: string): string[] {
  return value.split(",").map((item) => item.trim()).filter(Boolean);
}

function stageLabel(key: string): string {
  return {
    eligible: "Ammessi al prefilter",
    prefiltered: "Dopo gli indici",
    hard_filtered: "Dopo i vincoli",
    scored: "Punteggiati",
    returned: "In shortlist",
  }[key] ?? key;
}

export default function JobDetail() {
  const { id = "" } = useParams();
  const [job, setJob] = useState<JobDraft | null>(null);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [requirements, setRequirements] = useState<JobRequirements | null>(null);
  const [run, setRun] = useState<MatchRun | null>(null);
  const [candidates, setCandidates] = useState<MatchCandidate[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [openContact, setOpenContact] = useState<string | null>(null);
  const [message, setMessage] = useState("");
  const [contacted, setContacted] = useState<Record<string, string>>({});
  const poll = useRef<{ runId: string; attempts: number }>({ runId: "", attempts: 0 });

  useEffect(() => {
    let active = true;
    void getJob(id)
      .then(async (next) => {
        if (!active) return;
        setJob(next);
        setTitle(next.title);
        setDescription(next.description);
        setRequirements(next.requirements);
        // L'ultima shortlist resta visibile dopo un ricaricamento della pagina.
        const previous = await getLatestRun(id).catch(() => null);
        if (!active || !previous) return;
        setRun(previous);
        if (previous.status === "completed") {
          setCandidates(await getCandidates(previous.id).catch(() => []));
        }
      })
      .catch((cause: unknown) => {
        if (active) setError(cause instanceof Error ? cause.message : "Bozza non trovata.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [id]);

  useEffect(() => {
    if (!run || (run.status !== "queued" && run.status !== "running")) return;
    if (poll.current.runId !== run.id) {
      poll.current = { runId: run.id, attempts: 0 };
    }
    if (poll.current.attempts >= POLL_MAX_ATTEMPTS) {
      setError(
        "Il matching non ha risposto in tempo. Apri la dashboard e riprova tra poco.",
      );
      return;
    }
    const attempt = poll.current.attempts;
    poll.current.attempts = attempt + 1;
    let active = true;
    const timer = window.setTimeout(() => {
      void getRun(run.id)
        .then(async (next) => {
          if (!active) return;
          setRun(next);
          if (next.status === "completed") {
            const rows = await getCandidates(next.id);
            if (active) setCandidates(rows);
          }
          if (next.status === "failed") {
            setError("Il matching non è riuscito. Riprova tra poco.");
          }
        })
        .catch((cause: unknown) => {
          if (active) setError(cause instanceof Error ? cause.message : "Polling non riuscito.");
        });
    }, Math.min(POLL_FIRST_DELAY_MS * (attempt + 1), POLL_MAX_DELAY_MS));
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [run]);

  function patch<K extends keyof JobRequirements>(key: K, value: JobRequirements[K]) {
    setRequirements((current) => (current ? { ...current, [key]: value } : current));
  }

  function toggleMode(mode: WorkMode, checked: boolean) {
    if (!requirements) return;
    const next = checked
      ? [...new Set([...requirements.work_modes, mode])]
      : requirements.work_modes.filter((item) => item !== mode);
    patch("work_modes", next);
  }

  async function save() {
    if (!requirements) return;
    setError(null);
    setNotice(null);
    setBusy(true);
    try {
      const next = await updateJob(id, { title, description, requirements });
      setJob(next);
      setRequirements(next.requirements);
      setNotice("Requisiti salvati. Il prossimo matching userà questa versione.");
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Salvataggio non riuscito.");
    } finally {
      setBusy(false);
    }
  }

  async function analyze() {
    if (!requirements) return;
    setError(null);
    setNotice(null);
    setBusy(true);
    try {
      const next = await analyzeJob(id, requirements);
      setJob(next);
      setTitle(next.title);
      setDescription(next.description);
      setRequirements(next.requirements);
      setNotice("Analisi completata. Controlla i requisiti prima di avviare il matching.");
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Analisi non riuscita.");
    } finally {
      setBusy(false);
    }
  }

  async function start() {
    if (!requirements) return;
    setError(null);
    setNotice(null);
    setBusy(true);
    try {
      const next = await startMatch(id);
      setRun(next);
      if (next.status === "completed") {
        setCandidates(await getCandidates(next.id));
      }
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Avvio non riuscito.");
    } finally {
      setBusy(false);
    }
  }

  async function sendContact(resultId: string) {
    setError(null);
    setBusy(true);
    try {
      await requestContact(resultId, message);
      setContacted((current) => ({ ...current, [resultId]: "Richiesta inviata. Il contatto resta nascosto finché il candidato non risponde." }));
      setOpenContact(null);
      setMessage("");
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Richiesta non riuscita.");
    } finally {
      setBusy(false);
    }
  }

  if (loading) return <div className="page-loading">Caricamento bozza…</div>;
  if (error && !job) {
    return (
      <div className="empty-state">
        <CircleAlert size={28} />
        <h2>Bozza non disponibile.</h2>
        <p>{error}</p>
        <Link to="/dashboard" className="button button-small">Torna alla dashboard</Link>
      </div>
    );
  }
  if (!job || !requirements) return null;

  return (
    <>
      <Link to="/dashboard" className="back-link"><ArrowLeft size={15} /> Dashboard</Link>
      <section className="dashboard-head">
        <div>
          <p className="eyebrow">Job draft</p>
          <h1>{job.title}</h1>
          <p className="quiet">Creata {job.created_at ? new Date(job.created_at).toLocaleDateString("it-IT") : "—"} · requisiti deterministici modificabili</p>
        </div>
        <StatusBadge status={job.status} />
      </section>

      {error ? <div className="notice notice-error">{error}</div> : null}
      {notice ? <div className="notice notice-success">{notice}</div> : null}

      <div className="job-layout">
        <section className="panel form-stack">
          <div className="panel-title"><span>Annuncio</span></div>
          <label>
            Titolo
            <input value={title} onChange={(event) => setTitle(event.target.value)} />
          </label>
          <label>
            Descrizione
            <textarea rows={9} value={description} onChange={(event) => setDescription(event.target.value)} />
          </label>
          <div className="form-actions">
            <button type="button" className="button button-secondary" onClick={() => void save()} disabled={busy}>
              <Save size={15} /> Salva
            </button>
            <button type="button" className="button button-secondary" onClick={() => void analyze()} disabled={busy}>
              <Sparkles size={15} /> Analizza di nuovo
            </button>
          </div>
        </section>

        <section className="panel form-stack">
          <div className="panel-title"><span>Requisiti per il matching</span></div>
          <label>
            Famiglie di ruolo
            <input value={csv(requirements.role_families)} onChange={(event) => patch("role_families", fromCsv(event.target.value))} placeholder="software, data" />
          </label>
          <label>
            Competenze obbligatorie
            <input value={csv(requirements.must_have_skills)} onChange={(event) => patch("must_have_skills", fromCsv(event.target.value))} placeholder="python, postgresql" />
          </label>
          <label>
            Competenze preferenziali
            <input value={csv(requirements.nice_to_have_skills)} onChange={(event) => patch("nice_to_have_skills", fromCsv(event.target.value))} placeholder="docker, aws" />
          </label>
          <div className="form-row">
            <label>
              Lingue
              <input value={csv(requirements.languages)} onChange={(event) => patch("languages", fromCsv(event.target.value))} placeholder="italian, english" />
            </label>
            <label>
              Località
              <input value={csv(requirements.locations)} onChange={(event) => patch("locations", fromCsv(event.target.value))} placeholder="milano, roma" />
            </label>
          </div>
          <div className="form-row form-row-three">
            <label>
              Seniority minima
              <input type="number" min={1} max={5} value={requirements.seniority_min} onChange={(event) => patch("seniority_min", Number(event.target.value))} />
            </label>
            <label>
              Seniority massima
              <input type="number" min={1} max={5} value={requirements.seniority_max} onChange={(event) => patch("seniority_max", Number(event.target.value))} />
            </label>
            <label>
              Anni minimi
              <input type="number" min={0} max={60} step={0.5} value={requirements.min_years} onChange={(event) => patch("min_years", Number(event.target.value))} />
            </label>
          </div>
          <div className="field-label">Modalità di lavoro</div>
          <div className="mode-row">
            {MODES.map((mode) => (
              <label key={mode.value} className="check-line">
                <input type="checkbox" checked={requirements.work_modes.includes(mode.value)} onChange={(event) => toggleMode(mode.value, event.target.checked)} />
                <span>{mode.label}</span>
              </label>
            ))}
          </div>
          <label className="check-line">
            <input type="checkbox" checked={requirements.remote_ok} onChange={(event) => patch("remote_ok", event.target.checked)} />
            <span>Accetto candidati full remote</span>
          </label>
          <button type="button" className="button button-full" onClick={() => void start()} disabled={busy || !requirements.role_families.length}>
            {busy ? "Avvio…" : "Avvia matching"} <Play size={15} />
          </button>
          <p className="quiet small">
            Il primo filtro avviene nel database. Il punteggio usa solo i candidati rimasti
            e mostra sempre le componenti.
          </p>
        </section>
      </div>

      {run ? (
        <section className="panel run-panel">
          <div className="panel-title">
            <span><LoaderCircle size={16} className={run.status === "running" || run.status === "queued" ? "spin" : ""} /> Run di matching</span>
            <StatusBadge status={run.status} />
          </div>
          <div className="stage-strip">
            {Object.entries(run.stage_counts).map(([key, value]) => (
              <div key={key} className="stage-stat">
                <span>{stageLabel(key)}</span>
                <strong>{value}</strong>
              </div>
            ))}
            {!Object.keys(run.stage_counts).length ? <span className="quiet">Calcolo degli stadi in corso…</span> : null}
          </div>
          {run.prefilter_count ? (
            <p className="quiet small">
              {run.prefilter_count} profili caricati dopo il pre-filtro, {run.scored_count} punteggiati.
              Il database non ha scorso l’intero archivio.
            </p>
          ) : null}
          {run.error ? <p className="form-error">{run.error}</p> : null}
        </section>
      ) : null}

      {candidates.length ? (
        <section className="candidate-section">
          <div className="section-heading">
            <div>
              <p className="eyebrow">Shortlist spiegata</p>
              <h2>{candidates.length} candidati</h2>
            </div>
            <p className="quiet">Ref pseudonime. Nessun contatto finché il candidato non acconsente.</p>
          </div>
          <div className="candidate-grid">
            {candidates.map((candidate) => (
              <article key={candidate.id} className="candidate-card">
                <div className="candidate-top">
                  <div className="score-ring" style={{ "--score": `${candidate.score * 3.6}deg` } as React.CSSProperties}>
                    <strong>{candidate.score.toFixed(0)}</strong>
                    <span>score</span>
                  </div>
                  <div>
                    <span className="rank">#{candidate.rank}</span>
                    <h3>{candidate.candidate_ref}</h3>
                    <p className="quiet small">{candidate.explanation}</p>
                    {candidate.is_demo ? <span className="demo-chip">profilo demo</span> : null}
                  </div>
                </div>
                <div className="score-components">
                  {(candidate.breakdown.components ?? []).map((component) => (
                    <div key={component.key} className="score-row">
                      <span>{component.key}</span>
                      <div className="score-track"><i style={{ width: `${Math.max(2, component.score * 100)}%` }} /></div>
                      <b>{Math.round(component.score * 100)}</b>
                    </div>
                  ))}
                </div>
                <div className="skill-lines">
                  <p><span>In comune</span> {(candidate.breakdown.matched_skills ?? []).join(" · ") || "—"}</p>
                  <p><span>Mancanti</span> {(candidate.breakdown.missing_skills ?? []).join(" · ") || "nessuna"}</p>
                </div>
                {contacted[candidate.id] ? (
                  <p className="contact-done">{contacted[candidate.id]}</p>
                ) : openContact === candidate.id ? (
                  <div className="contact-form">
                    <textarea rows={3} value={message} onChange={(event) => setMessage(event.target.value)} placeholder="Scrivi perché vorresti parlare con questa persona…" />
                    <div className="form-actions">
                      <button type="button" className="button button-small" disabled={busy || message.trim().length < 20} onClick={() => void sendContact(candidate.id)}>
                        Invia richiesta <Send size={14} />
                      </button>
                      <button type="button" className="text-link" onClick={() => setOpenContact(null)}>Annulla</button>
                    </div>
                  </div>
                ) : (
                  <button type="button" className="button button-secondary button-small" onClick={() => { setOpenContact(candidate.id); setMessage(""); }}>
                    Richiedi contatto <ArrowRight size={14} />
                  </button>
                )}
              </article>
            ))}
          </div>
        </section>
      ) : null}

      {candidates.length ? (
        <QuestionnairePanel jobId={id} candidates={candidates} />
      ) : null}
    </>
  );
}
