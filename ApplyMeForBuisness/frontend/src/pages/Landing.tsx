import { ArrowRight, Check, Filter, Fingerprint, Radar, ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";

const stages = [
  { n: "01", title: "Gate", copy: "Solo aziende verificate e candidati con opt-in." },
  { n: "02", title: "Indici", copy: "Ruolo, seniority, lingue e competenze riducono il set." },
  { n: "03", title: "Score", copy: "Fino a 100 candidati con motivazioni leggibili." },
];

export default function Landing() {
  return (
    <>
      <section className="hero">
        <div className="hero-copy">
          <p className="eyebrow">Recruiting workspace · accesso su verifica</p>
          <h1>
            Assumi per <em>affinità</em>,<br />
            non per parole chiave.
          </h1>
          <p className="hero-lede">
            Carica la bozza di un annuncio. ApplyMe confronta i requisiti con una
            proiezione consensuale dei candidati, filtra migliaia di profili prima
            del punteggio e ti mostra perché una persona è rilevante.
          </p>
          <div className="hero-actions">
            <Link to="/iscriviti" className="button button-large">
              Richiedi accesso business <ArrowRight size={17} />
            </Link>
            <Link to="/prezzi" className="text-link">
              Vedi prezzi e piani
            </Link>
            <Link to="/accedi" className="text-link">
              Hai già un account? Accedi
            </Link>
          </div>
          <p className="hero-fineprint">
            <ShieldCheck size={15} /> Nessun CV privato viene letto dai recruiter.
          </p>
        </div>

        <div className="hero-board" aria-label="Schema della pipeline di matching">
          <div className="board-top">
            <span>Pipeline / live</span>
            <span className="pill pill-lime">100% deterministico</span>
          </div>
          <div className="board-title">
            <span>Backend Engineer</span>
            <span className="board-mono">MIL / REMOTE</span>
          </div>
          <div className="funnel">
            <div className="funnel-row">
              <span>Profili indicizzati</span>
              <b>12.480</b>
            </div>
            <div className="funnel-bar"><i style={{ width: "100%" }} /></div>
            <div className="funnel-row">
              <span>Pre-filtro strutturato</span>
              <b>486</b>
            </div>
            <div className="funnel-bar"><i style={{ width: "34%" }} /></div>
            <div className="funnel-row">
              <span>Hard constraints</span>
              <b>124</b>
            </div>
            <div className="funnel-bar"><i style={{ width: "15%" }} /></div>
            <div className="funnel-row">
              <span>Shortlist spiegata</span>
              <b>38</b>
            </div>
            <div className="funnel-bar"><i style={{ width: "7%" }} /></div>
          </div>
          <div className="board-foot">
            <span><Filter size={13} /> 3 stadi prima dello scoring</span>
            <span><Fingerprint size={13} /> ref pseudonima</span>
          </div>
        </div>
      </section>

      <section className="principles">
        <div className="section-intro">
          <p className="eyebrow">Perché non una scansione completa</p>
          <h2>La shortlist nasce prima del modello.</h2>
          <p>
            Con migliaia di profili, scorrere ogni riga a ogni annuncio è la scelta
            sbagliata. Il database fa il lavoro pesante con indici dedicati; il
            ranking interviene solo sul set già ridotto.
          </p>
        </div>
        <div className="stage-grid">
          {stages.map((stage) => (
            <article key={stage.n} className="stage-card">
              <span className="stage-number">{stage.n}</span>
              <h3>{stage.title}</h3>
              <p>{stage.copy}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="split-band">
        <div>
          <p className="eyebrow">Controllo umano</p>
          <h2>Ogni azienda passa dall’admin.</h2>
          <p>
            La registrazione business invia una richiesta all’admin di ApplyMe.
            L’accesso a bozze e matching resta bloccato finché ragione sociale,
            referente e dati fiscali non sono verificati.
          </p>
        </div>
        <ul className="check-list">
          <li><Check size={16} /> Email automatica all’admin, con coda se SMTP non è configurato.</li>
          <li><Check size={16} /> Stato dell’azienda nel database, non nei metadata del token.</li>
          <li><Check size={16} /> Audit di approvazioni, rifiuti e sospensioni.</li>
        </ul>
      </section>

      <section className="closing-cta">
        <Radar size={28} />
        <h2>Meno rumore. Più colloqui giusti.</h2>
        <p>Il portale business è separato dall’app consumer e pronto per il deploy.</p>
        <Link to="/iscriviti" className="button button-large">
          Inizia la verifica <ArrowRight size={17} />
        </Link>
      </section>
    </>
  );
}
