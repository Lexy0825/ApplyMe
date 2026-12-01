import { ArrowRight, Check, Filter, Fingerprint, Radar, ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";

const stages = [
  {
    n: "01",
    title: "Verifica",
    copy: "Solo aziende verificate e candidati che hanno dato il consenso a essere trovati.",
  },
  {
    n: "02",
    title: "Filtri",
    copy: "Ruolo, seniority, lingue e competenze riducono il set prima di qualsiasi punteggio.",
  },
  {
    n: "03",
    title: "Punteggio",
    copy: "Fino a 100 candidati ordinati, con il motivo di ogni posizione e i pesi dichiarati.",
  },
];

export default function Landing() {
  return (
    <>
      <section className="hero">
        <div className="hero-copy">
          <p className="eyebrow">ApplyMe for Business</p>
          <h1>Una shortlist spiegata, per ogni annuncio.</h1>
          <p className="hero-lede">
            Carica la bozza dell&apos;annuncio: ApplyMe estrae i requisiti, te li fa correggere e
            cerca tra i profili che hanno dato il consenso. Ricevi fino a 100 candidati ordinati,
            con il motivo di ogni posizione. I CV privati non si aprono: nome ed email arrivano
            solo se il candidato accetta la richiesta di contatto.
          </p>
          <div className="hero-actions">
            <Link to="/iscriviti" className="button button-large">
              Richiedi accesso <ArrowRight size={17} />
            </Link>
            <Link to="/prezzi" className="text-link">
              Vedi prezzi e piani
            </Link>
            <Link to="/accedi" className="text-link">
              Hai già un account? Accedi
            </Link>
          </div>
          <p className="hero-fineprint">
            <ShieldCheck size={15} /> Verifica dell&apos;azienda prima di attivare il matching.
          </p>
        </div>

        <div className="hero-board" aria-label="Schema della selezione dei candidati">
          <div className="board-top">
            <span>Esempio di run</span>
            <span className="pill pill-lime">100% deterministico</span>
          </div>
          <div className="board-title">
            <span>Backend Engineer</span>
            <span className="board-mono">MIL / REMOTE</span>
          </div>
          <div className="funnel">
            <div className="funnel-row">
              <span>Profili nel database</span>
              <b>12.480</b>
            </div>
            <div className="funnel-bar">
              <i style={{ width: "100%" }} />
            </div>
            <div className="funnel-row">
              <span>Dopo i filtri strutturati</span>
              <b>486</b>
            </div>
            <div className="funnel-bar">
              <i style={{ width: "34%" }} />
            </div>
            <div className="funnel-row">
              <span>Requisiti obbligatori</span>
              <b>124</b>
            </div>
            <div className="funnel-bar">
              <i style={{ width: "15%" }} />
            </div>
            <div className="funnel-row">
              <span>Shortlist con motivazione</span>
              <b>38</b>
            </div>
            <div className="funnel-bar">
              <i style={{ width: "7%" }} />
            </div>
          </div>
          <div className="board-foot">
            <span>
              <Filter size={13} /> 3 stadi prima del punteggio
            </span>
            <span>
              <Fingerprint size={13} /> profili pseudonimi
            </span>
          </div>
        </div>
      </section>

      <section className="principles">
        <div className="section-intro">
          <p className="eyebrow">Come si forma la shortlist</p>
          <h2>Tre passaggi prima del punteggio.</h2>
          <p>
            Con migliaia di profili, leggerli tutti a ogni annuncio non è realistico. Il database
            restringe il set con indici dedicati; il punteggio interviene solo sui profili che
            restano e ogni componente del punteggio è visibile.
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
          <p className="eyebrow">Prima di iniziare</p>
          <h2>Ogni azienda viene verificata.</h2>
          <p>
            La registrazione business invia una richiesta all&apos;admin di ApplyMe. Bozze e
            matching restano bloccati finché ragione sociale, referente e dati fiscali non sono
            controllati: di solito entro 48 ore lavorative.
          </p>
        </div>
        <ul className="check-list">
          <li>
            <Check size={16} /> Email automatica all&apos;admin; se l&apos;invio non è configurato
            la richiesta resta in coda.
          </li>
          <li>
            <Check size={16} /> Stato dell&apos;azienda nel database, non nel token di accesso.
          </li>
          <li>
            <Check size={16} /> Registro di approvazioni, rifiuti e sospensioni.
          </li>
        </ul>
      </section>

      <section className="closing-cta">
        <Radar size={28} />
        <h2>Prova una posizione, senza impegno.</h2>
        <p>
          Il piano Pilot dura 14 giorni, non richiede carta e include una posizione con 10
          candidati. Serve a capire se la shortlist spiegata convince chi assume.
        </p>
        <Link to="/iscriviti" className="button button-large">
          Inizia la verifica <ArrowRight size={17} />
        </Link>
      </section>
    </>
  );
}
