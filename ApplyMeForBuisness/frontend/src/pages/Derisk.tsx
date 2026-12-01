import { Link } from "react-router-dom";

const levers = [
  {
    title: "Separare i due prodotti",
    gain: "Alto",
    text:
      "Il tailoring del CV lavora per il candidato, non valuta persone per un terzo: sta in un prodotto con finalità distinta. L'alto rischio resta confinato al matching aziendale, dove non si può evitare.",
  },
  {
    title: "Nessun LLM nel punteggio",
    gain: "Alto",
    text:
      "Il ranking è una formula deterministica con pesi dichiarati e versione. Stesso input, stesso punteggio, spiegazione per componente: è la difesa più solida su accuratezza e riproducibilità.",
  },
  {
    title: "Nessuno scarto automatico",
    gain: "Alto",
    text:
      "Il sistema non rifiuta candidati e non decide assunzioni. La shortlist è un ordine di lettura: la decisione resta un atto umano documentato, che è ciò che l'art. 14 chiede.",
  },
  {
    title: "Solo dati consensuali e pseudonimi",
    gain: "Alto",
    text:
      "Si legge una proiezione strutturata, non il CV. Nome ed email compaiono solo dopo che la persona accetta la richiesta di contatto: riduce il rischio GDPR e quello reputazionale insieme.",
  },
  {
    title: "Registri e spiegazioni",
    gain: "Medio",
    text:
      "Ogni run è ricostruibile: requisiti, candidati valutati, punteggi, pesi usati. Conservazione sei mesi. Serve a rispondere a un reclamo in giorni, non a ricostruire a memoria.",
  },
  {
    title: "Trasparenza verso il candidato",
    gain: "Medio",
    text:
      "Informativa art. 50 già in vigore, con la spiegazione di dove c'è un modello linguistico e dove no, e un indirizzo per chiedere una spiegazione entro 30 giorni.",
  },
];

const myths = [
  {
    claim: "\"L'AI non decide, quindi non è alto rischio\"",
    why:
      "Falso. L'Allegato III guarda la finalità: analizzare e filtrare candidature. La sorveglianza umana è un obbligo in più, non un'esenzione.",
  },
  {
    claim: "\"È deterministico, quindi non è un sistema AI\"",
    why:
      "Il punto non è la tecnologia ma l'uso. Un sistema che profila persone per valutare candidature rientra comunque; la determinsticità aiuta su trasparenza e accuratezza, non sulla classificazione.",
  },
  {
    claim: "\"Lo decide il cliente, la responsabilità è sua\"",
    why:
      "L'art. 25 rende provider chi immette il sistema sul mercato con il proprio nome. Il cliente è deployer: ha obblighi propri, non assorbe i nostri.",
  },
  {
    claim: "\"Tanto gli obblighi slittano ancora\"",
    why:
      "Gli obblighi per i sistemi standalone dell'Allegato III sono al 2 dicembre 2027. La trasparenza è già in vigore. Non è tempo da perdere, è tempo da usare.",
  },
];

export default function Derisk() {
  return (
    <div style={{ display: "grid", gap: "2.5rem", maxWidth: "62rem" }}>
      <section>
        <p className="eyebrow">De-risk · strategia</p>
        <h1>Ridurre l&apos;esposizione, non nasconderla.</h1>
        <p className="prose">
          Questa pagina elenca le scelte di prodotto che abbassano davvero il rischio e,
          sotto, le frasi che sembrano scorciatoie e non lo sono. Serve a chi deve decidere
          se comprare: le stesse leve valgono per noi come provider.
        </p>
      </section>

      <section>
        <p className="eyebrow">Le leve</p>
        <h2>Cosa riduce il rischio</h2>
        <div className="derisk-grid">
          {levers.map((lever) => (
            <article key={lever.title} className="derisk-card">
              <div className="derisk-head">
                <h3>{lever.title}</h3>
                <span>{lever.gain}</span>
              </div>
              <p>{lever.text}</p>
            </article>
          ))}
        </div>
      </section>

      <section>
        <p className="eyebrow">Scorciatoie che non funzionano</p>
        <h2>Le quattro frasi che sentiamo</h2>
        <ul className="derisk-myths">
          {myths.map((myth) => (
            <li key={myth.claim}>
              <strong>{myth.claim}</strong>
              <span>{myth.why}</span>
            </li>
          ))}
        </ul>
      </section>

      <section>
        <p className="eyebrow">La scelta che conta</p>
        <h2>Search o evaluation?</h2>
        <p className="prose">
          Se un cliente vuole solo trovare persone che corrispondono a filtri che ha
          impostato, si può vendere ricerca: filtri deterministici, nessun ordinamento per
          merito, nessun punteggio comparativo. È l&apos;opzione a esposizione più bassa. Se
          vuole una shortlist ordinata dal migliore, allora è valutazione, e il fascicolo di{" "}
          <Link to="/compliance">conformità</Link> diventa obbligatorio. Le due cose non si
          possono raccontare come la stessa.
        </p>
      </section>

      <style>{`
        .derisk-grid { display: grid; gap: 1rem; grid-template-columns: repeat(auto-fit, minmax(17rem, 1fr)); margin-top: 1.2rem; }
        .derisk-card { border: 1px solid var(--line); border-radius: 16px; padding: 1.1rem 1.2rem; background: var(--surface); }
        .derisk-card h3 { margin: 0; font-size: 0.98rem; }
        .derisk-card p { margin: 0.5rem 0 0; font-size: 0.85rem; line-height: 1.5; color: var(--ink-soft); }
        .derisk-head { display: flex; align-items: baseline; justify-content: space-between; gap: 0.75rem; }
        .derisk-head span { font-size: 0.68rem; letter-spacing: 0.1em; text-transform: uppercase; color: var(--forest); border: 1px solid var(--line-strong); border-radius: 999px; padding: 0.1rem 0.45rem; }
        .derisk-myths { list-style: none; padding: 0; margin: 1.2rem 0 0; display: grid; gap: 0.9rem; }
        .derisk-myths li { border-top: 1px solid var(--line); padding-top: 0.9rem; display: grid; gap: 0.3rem; }
        .derisk-myths strong { font-size: 0.92rem; }
        .derisk-myths span { font-size: 0.85rem; line-height: 1.5; color: var(--ink-soft); }
      `}</style>
    </div>
  );
}
