import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowLeft, ArrowRight, FileText } from "lucide-react";
import { ApiError, createJob } from "../lib/api";

export default function JobNew() {
  const navigate = useNavigate();
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const job = await createJob({ title, description });
      navigate(`/annunci/${job.id}`);
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Creazione non riuscita.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="narrow-page">
      <Link to="/dashboard" className="back-link"><ArrowLeft size={15} /> Dashboard</Link>
      <div className="page-heading">
        <p className="eyebrow">Nuova bozza</p>
        <h1>Scrivi l’annuncio come lo pubblicheresti.</h1>
        <p>
          Non serve compilare un form rigido: incolla il testo. Al passaggio
          successivo estraiamo ruoli, competenze, seniority e modalità di lavoro,
          e potrai correggere tutto prima del matching.
        </p>
      </div>
      <form onSubmit={submit} className="panel form-stack">
        <div className="panel-title"><FileText size={18} /><span>Testo dell’annuncio</span></div>
        <label>
          Titolo
          <input required minLength={3} value={title} onChange={(event) => setTitle(event.target.value)} placeholder="Senior Backend Engineer" />
        </label>
        <label>
          Descrizione
          <textarea
            required
            minLength={20}
            rows={12}
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            placeholder="Chi cerchiamo, cosa farà la persona, competenze richieste, sede e modalità di lavoro…"
          />
        </label>
        {error ? <p className="form-error">{error}</p> : null}
        <div className="form-actions">
          <button type="submit" className="button" disabled={busy}>
            {busy ? "Salvataggio…" : "Salva bozza"} <ArrowRight size={16} />
          </button>
          <span className="quiet">La bozza non è pubblica e non contatta nessun candidato.</span>
        </div>
      </form>
    </section>
  );
}
