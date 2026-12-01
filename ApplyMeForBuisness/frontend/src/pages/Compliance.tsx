import { Link } from "react-router-dom";

interface Obligation {
  article: string;
  title: string;
  status: "fatto" | "parziale" | "in corso";
  how: string;
}

const obligations: Obligation[] = [
  {
    article: "Art. 9",
    title: "Sistema di gestione del rischio",
    status: "parziale",
    how:
      "Registro dei rischi versionato nel repository (docs/ai-act-scoring.md, sezione 8). Manca la revisione periodica formalizzata con un responsabile nominato.",
  },
  {
    article: "Art. 10",
    title: "Governance dei dati",
    status: "parziale",
    how:
      "Il matching legge solo la proiezione consensuale `candidate_search_profiles`, mai i CV privati. Test di bias pianificati, non ancora eseguiti su un dataset etichettato.",
  },
  {
    article: "Art. 11 e All. IV",
    title: "Documentazione tecnica",
    status: "fatto",
    how:
      "Descrizione del sistema, formula di scoring con pesi e versione, API, modello dati e dipendenze sono documentati in docs/. Il fascicolo va esportato in PDF alla firma del contratto.",
  },
  {
    article: "Art. 12",
    title: "Registrazione automatica degli eventi",
    status: "fatto",
    how:
      "`audit_log`, `agent_runs`, `agent_steps` e `business_match_runs` registrano esecuzione, esito e durata. I log applicativi redigono i campi personali.",
  },
  {
    article: "Art. 13",
    title: "Istruzioni per l'uso",
    status: "fatto",
    how:
      "Istruzioni per l'azienda cliente: cosa significa il punteggio, cosa non dice, quando serve la revisione umana. Consegna con il DPA.",
  },
  {
    article: "Art. 14",
    title: "Sorveglianza umana",
    status: "fatto",
    how:
      "Nessuno scarto automatico. La shortlist è un ordine di lettura, il profilo è pseudonimo finché il candidato non accetta il contatto, e ogni richiesta di contatto è una decisione umana.",
  },
  {
    article: "Art. 15",
    title: "Accuratezza, robustezza, cibersicurezza",
    status: "parziale",
    how:
      "Lo scoring è deterministico e riproducibile, con test di regressione. Manca un piano di test di robustezza sugli input avversariali.",
  },
  {
    article: "Art. 26",
    title: "Obblighi del deployer",
    status: "in corso",
    how:
      "In capo all'azienda cliente: uso conforme, informativa ai candidati, sorveglianza umana nominata. Li supportiamo con questa pagina, il registro e la formazione.",
  },
  {
    article: "Art. 27",
    title: "Valutazione d'impatto sui diritti fondamentali",
    status: "in corso",
    how:
      "Obbligatoria per gli enti pubblici, quindi per gli atenei: la FRIA si fa insieme al cliente, con il nostro template.",
  },
];

const facts = [
  ["Classificazione", "Allegato III, punto 4(a): selezione e valutazione dei candidati"],
  ["Ruolo di ApplyMe", "Provider del sistema (Art. 25): il marchio è il nostro"],
  ["Ruolo del cliente", "Deployer (Art. 26): uso, informativa, sorveglianza umana"],
  ["Esclusione Art. 6(3)", "Non applicabile: il sistema profila e il punteggio influenza l'esito"],
  ["Obblighi alto rischio", "Dal 2 dicembre 2027 (Reg. UE 2026/1744)"],
  ["Trasparenza Art. 50", "Già in vigore dal 2 agosto 2026"],
  ["Divieti Art. 5", "Già in vigore: nessun riconoscimento delle emozioni, nessun social scoring"],
];

const statusColor: Record<Obligation["status"], string> = {
  fatto: "var(--forest)",
  parziale: "#9a6b00",
  "in corso": "var(--ink-soft)",
};

export default function Compliance() {
  return (
    <div style={{ display: "grid", gap: "2.5rem", maxWidth: "62rem" }}>
      <section>
        <p className="eyebrow">Conformità · AI Act (Reg. UE 2024/1689)</p>
        <h1>Il matching è ad alto rischio. Ecco come lo gestiamo.</h1>
        <p className="prose">
          La selezione dei candidati è nell&apos;Allegato III dell&apos;AI Act. Non lo
          nascondiamo e non lo aggiriamo: questa pagina elenca gli obblighi che ci
          riguardano, cosa è già implementato, cosa è parziale e cosa resta da fare prima
          del 2 dicembre 2027. È la stessa documentazione che consegniamo con il DPA.
        </p>
        <p className="small quiet">
          La trasparenza dell&apos;art. 50 è invece già applicabile: la trovi nella pagina
          informativa del sito consumer. Qui parliamo del fascicolo tecnico per le aziende.
        </p>
      </section>

      <section>
        <p className="eyebrow">In sintesi</p>
        <h2>I fatti, senza giri di parole</h2>
        <table className="compliance-table">
          <tbody>
            {facts.map(([label, value]) => (
              <tr key={label}>
                <th scope="row">{label}</th>
                <td>{value}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section>
        <p className="eyebrow">Fascicolo</p>
        <h2>Obblighi e stato reale</h2>
        <p className="small quiet">
          &quot;Parziale&quot; vuol dire che sappiamo cosa manca e che non è coperto da una
          dichiarazione di intenti. Se un obbligo non è coperto, lo scriviamo qui.
        </p>
        <div className="compliance-grid">
          {obligations.map((item) => (
            <article key={item.article} className="compliance-card">
              <div className="compliance-head">
                <strong>{item.article}</strong>
                <span style={{ color: statusColor[item.status] }}>{item.status}</span>
              </div>
              <h3>{item.title}</h3>
              <p>{item.how}</p>
            </article>
          ))}
        </div>
      </section>

      <section>
        <p className="eyebrow">Cosa non facciamo</p>
        <h2>I limiti sono di prodotto, non di contratto</h2>
        <ul className="prose">
          <li>Nessun riconoscimento delle emozioni o dei tratti della personalità.</li>
          <li>Nessuna decisione automatica di scarto: non rifiutiamo candidati.</li>
          <li>Nessun punteggio generato da un modello linguistico: il ranking è deterministico.</li>
          <li>Nessun addestramento di modelli sui CV dei candidati.</li>
          <li>Nessun contatto diretto senza consenso esplicito della persona.</li>
        </ul>
      </section>

      <section>
        <p className="eyebrow">Prossimo passo</p>
        <h2>Come si usa questa pagina</h2>
        <p className="prose">
          In gara, questa è la risposta alla domanda &quot;siete conformi all&apos;AI
          Act?&quot;. Non è una certificazione: è lo stato del fascicolo, con le date e i
          punti aperti. La strategia di riduzione del rischio è nella pagina{" "}
          <Link to="/derisk">de-risk</Link>.
        </p>
      </section>

      <style>{`
        .compliance-table { width: 100%; border-collapse: collapse; font-size: 0.88rem; }
        .compliance-table th { text-align: left; width: 14rem; padding: 0.6rem 0.7rem; border-top: 1px solid var(--line); font-family: var(--font-sans); font-size: 0.74rem; letter-spacing: 0.08em; text-transform: uppercase; color: var(--ink-soft); }
        .compliance-table td { padding: 0.6rem 0.7rem; border-top: 1px solid var(--line); }
        .compliance-grid { display: grid; gap: 1rem; grid-template-columns: repeat(auto-fit, minmax(17rem, 1fr)); margin-top: 1.2rem; }
        .compliance-card { border: 1px solid var(--line); border-radius: 16px; padding: 1.1rem 1.2rem; background: var(--surface); }
        .compliance-card h3 { margin: 0.4rem 0; font-size: 1rem; }
        .compliance-card p { margin: 0; font-size: 0.85rem; line-height: 1.5; color: var(--ink-soft); }
        .compliance-head { display: flex; align-items: baseline; justify-content: space-between; gap: 0.5rem; font-size: 0.75rem; letter-spacing: 0.08em; text-transform: uppercase; }
      `}</style>
    </div>
  );
}
