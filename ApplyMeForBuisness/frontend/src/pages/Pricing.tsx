import { Check, Minus } from "lucide-react";
import { Link } from "react-router-dom";

const plans = [
  {
    name: "Pilot",
    price: "0 €",
    cadence: "14 giorni",
    pitch: "Una posizione, una shortlist, per vedere se il punteggio spiega davvero qualcosa.",
    cta: "Richiedi il Pilot",
    highlight: false,
    points: [
      "1 posizione attiva",
      "10 candidati in shortlist",
      "1 utente",
      "Verifica azienda inclusa",
      "Nessuna carta richiesta",
    ],
  },
  {
    name: "Starter",
    price: "390 €",
    cadence: "al mese · 3.900 €/anno · prezzo di lancio",
    pitch: "La PMI che assume 2-5 persone l'anno e vuole smettere di leggere CV a caso.",
    cta: "Scegli Starter",
    highlight: true,
    points: [
      "5 posizioni attive",
      "40 richieste di contatto al mese",
      "3 utenti",
      "Analisi automatica dei requisiti",
      "Export CSV della shortlist",
      "DPA e documentazione AI Act",
    ],
  },
  {
    name: "Growth",
    price: "990 €",
    cadence: "al mese · 9.900 €/anno · prezzo di lancio",
    pitch: "Chi assume in continuo e ha bisogno di più sedi, più ruoli, più persone.",
    cta: "Scegli Growth",
    highlight: false,
    points: [
      "20 posizioni attive",
      "150 richieste di contatto al mese",
      "10 utenti con ruoli",
      "Priorità nel calcolo delle shortlist",
      "Storico completo delle run",
      "Onboarding guidato (1h)",
    ],
  },
  {
    name: "Agency",
    price: "2.490 €",
    cadence: "al mese · 24.900 €/anno · prezzo di lancio",
    pitch: "Agenzie e RPO che lavorano su mandato per più aziende.",
    cta: "Parla con noi",
    highlight: false,
    points: [
      "Posizioni illimitate",
      "500 richieste di contatto al mese",
      "Utenti illimitati",
      "API e webhook",
      "Shortlist co-brandizzata",
      "Account manager dedicato",
    ],
  },
];

interface Row {
  label: string;
  values: (string | boolean)[];
}

const rows: Row[] = [
  { label: "Posizioni attive", values: ["1", "5", "20", "illimitate"] },
  { label: "Candidati per shortlist", values: ["10", "100", "100", "100"] },
  { label: "Richieste di contatto / mese", values: ["3", "40", "150", "500"] },
  { label: "Utenti inclusi", values: ["1", "3", "10", "illimitati"] },
  { label: "Estrazione requisiti dall'annuncio", values: [true, true, true, true] },
  { label: "Punteggio spiegato per componente", values: [true, true, true, true] },
  { label: "Lettura di CV privati o contatti diretti", values: [false, false, false, false] },
  { label: "Export CSV", values: [false, true, true, true] },
  { label: "API e webhook", values: [false, false, false, true] },
  { label: "Verifica azienda e audit delle decisioni", values: [true, true, true, true] },
  { label: "DPA + documentazione AI Act", values: [true, true, true, true] },
  { label: "Onboarding", values: ["self-service", "email", "1h guidata", "dedicato"] },
  { label: "Match run / mese", values: ["5", "20", "60", "200"] },
  { label: "Posizioni davvero illimitate", values: [false, false, false, false] },
  { label: "Oltre il tetto", values: ["bloccato", "8 €/contatto", "6 €/contatto", "5 €/contatto"] },
];

const extras = [
  {
    name: "Contatti oltre il tetto",
    price: "da 5 €",
    detail: "per richiesta di contatto oltre quelle incluse nel piano",
    copy:
      "Il contatto resta una richiesta: il candidato deve accettare di condividerlo. Non vendiamo indirizzi, vendiamo l'accesso alla piattaforma.",
  },
  {
    name: "Setup multi-sede",
    price: "290 €",
    detail: "una tantum",
    copy:
      "Mappatura di più sedi e famiglie di ruolo sui nostri filtri, con verifica dei requisiti obbligatori.",
  },
  {
    name: "Campus",
    price: "da 3.500 €",
    detail: "setup una tantum + 2.900 €/anno per atenei e ITS",
    copy:
      "Database di studenti profilati, 500 profili attivi inclusi e 1.500 tailoring l'anno. Il setup copre DPIA, valutazione di conformità e documentazione tecnica.",
  },
];

const faqs = [
  {
    q: "Che differenza c'è rispetto a un job board?",
    a: "Un job board ti vende visibilità e ti lascia centinaia di candidature da leggere. Qui carichi la bozza dell'annuncio, i requisiti vengono estratti e resi modificabili, e ricevi una shortlist ordinata con il motivo di ogni posizione — senza leggere un solo CV privato.",
  },
  {
    q: "Come verificate un'azienda?",
    a: "Registrazione con email confermata, dati aziendali e referente, poi approvazione manuale da parte nostra. Lo stato vive nel database, non nel token: finché non sei verificato ogni endpoint di matching risponde 403.",
  },
  {
    q: "Vediamo i CV dei candidati?",
    a: "No. Vedete una proiezione strutturata e pseudonima del profilo (ruoli, competenze, seniority, lingue, località, modalità). Nome ed email compaiono solo dopo che il candidato accetta la vostra richiesta di contatto.",
  },
  {
    q: "Il punteggio è generato da un'AI?",
    a: "No. Il ranking è deterministico con pesi dichiarati: competenze 35%, ruolo 25%, seniority 15%, località e modalità 10%, attività recente 10%, lingue 5%. Stesso input, stesso punteggio, ogni componente visibile. L'AI generativa serve solo a estrarre i requisiti dall'annuncio, e resta modificabile.",
  },
  {
    q: "Cosa serve per l'AI Act?",
    a: "Il matching per la selezione rientra nell'Allegato III: le obbligazioni per i sistemi ad alto rischio si applicano dal 2 dicembre 2027, mentre la trasparenza è già in vigore. Vi diamo documentazione tecnica, descrizione dei pesi, registri delle esecuzioni e supporto per sorveglianza umana e informativa ai candidati.",
  },
  {
    q: "Quanto tempo serve per la prima shortlist?",
    a: "Verifica azienda entro 48 ore lavorative (manuale, non automatica). Dopo l'approvazione: bozza annuncio, analisi requisiti e prima run in pochi minuti.",
  },
  {
    q: "Si può disdire?",
    a: "Sì, con preavviso di 30 giorni dalla scadenza del periodo. I contratti annuali includono due mesi di servizio rispetto al mensile. Il Pilot non richiede carta e scade da solo.",
  },
];

function Cell({ value }: { value: string | boolean }) {
  if (value === true) {
    return (
      <span style={{ display: "inline-flex", color: "var(--forest)" }} title="incluso">
        <Check size={16} aria-hidden />
        <span className="sr-only">incluso</span>
      </span>
    );
  }
  if (value === false) {
    return (
      <span style={{ display: "inline-flex", color: "var(--ink-soft)", opacity: 0.55 }} title="non incluso">
        <Minus size={16} aria-hidden />
        <span className="sr-only">non incluso</span>
      </span>
    );
  }
  return <span>{value}</span>;
}

export default function Pricing() {
  return (
    <div className="pricing-page">
      <section style={{ maxWidth: "58rem" }}>
        <p className="eyebrow">Catalogo business · IVA esclusa</p>
        <h1>
          Paghi la shortlist,
          <br />
          non l&apos;archivio di CV.
        </h1>
        <p className="prose">
          Quattro piani per dimensioni diverse, con tetti dichiarati invece di &quot;illimitato&quot;:
          ogni piano dice quante posizioni, quante persone e quante run include, e cosa succede
          quando il tetto viene superato (la richiesta si blocca, non parte una fattura a
          sorpresa). Verifica dell&apos;azienda, DPA e documentazione AI Act sono inclusi in
          tutti i piani: non sono moduli a parte. I prezzi indicati sono quelli di lancio per i
          primi 10 clienti.
        </p>
        <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap", marginTop: "1.4rem" }}>
          <Link to="/iscriviti" className="button button-large">
            Inizia dal Pilot
          </Link>
          <a
            href="mailto:business@example.com?subject=Demo%20gratuita%20ApplyMe%20for%20Business"
            className="button button-secondary button-large"
          >
            Demo gratuita (30 min)
          </a>
          <Link to="/accedi" className="text-link" style={{ alignSelf: "center" }}>
            Hai già un account? Accedi
          </Link>
        </div>
      </section>

      <section className="price-grid">
        {plans.map((plan) => (
          <article
            key={plan.name}
            className={plan.highlight ? "price-card price-card-featured" : "price-card"}
          >
            <div className="price-head">
              <h2>{plan.name}</h2>
              {plan.highlight ? <span className="price-badge">consigliato</span> : null}
            </div>
            <p className="price-amount">{plan.price}</p>
            <p className="price-cadence">{plan.cadence}</p>
            <p className="price-pitch">{plan.pitch}</p>
            <ul className="price-list">
              {plan.points.map((point) => (
                <li key={point}>
                  <Check size={15} aria-hidden />
                  <span>{point}</span>
                </li>
              ))}
            </ul>
            <Link
              to={plan.name === "Agency" ? "/iscriviti" : "/iscriviti"}
              className={plan.highlight ? "button button-full button-large" : "button button-secondary button-full"}
            >
              {plan.cta}
            </Link>
          </article>
        ))}
      </section>

      <section className="price-extras">
        {extras.map((extra) => (
          <article key={extra.name} className="price-extra">
            <h3>{extra.name}</h3>
            <p className="price-amount-sm">{extra.price}</p>
            <p className="small quiet">{extra.detail}</p>
            <p className="small">{extra.copy}</p>
          </article>
        ))}
      </section>

      <section>
        <p className="eyebrow">Confronto completo</p>
        <h2>Cosa cambia fra i piani</h2>
        <div style={{ overflowX: "auto" }}>
          <table className="price-table">
            <thead>
              <tr>
                <th>Funzione</th>
                <th>Pilot</th>
                <th>Starter</th>
                <th>Growth</th>
                <th>Agency</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.label}>
                  <td>{row.label}</td>
                  {row.values.map((value, index) => (
                    <td key={`${row.label}-${index}`}>
                      <Cell value={value} />
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="split-band">
        <div>
          <p className="eyebrow">Come si compra</p>
          <h2>Verifica, contratto, fattura.</h2>
          <p>
            Nessun acquisto self-service immediato: prima verifichiamo l&apos;azienda, perché
            l&apos;accesso ai profili candidati è un accesso privilegiato. Dopo
            l&apos;approvazione ricevi contratto, DPA e credenziali del portale.
          </p>
        </div>
        <ul className="check-list">
          <li><Check size={16} /> Fattura elettronica italiana o fattura UE con VIES.</li>
          <li><Check size={16} /> Pagamento con carta, bonifico o SDD.</li>
          <li><Check size={16} /> Prezzi bloccati 12 mesi sul piano annuale.</li>
        </ul>
      </section>

      <section>
        <p className="eyebrow">Domande frequenti</p>
        <h2>Le obiezioni che sentiamo davvero</h2>
        {faqs.map((faq) => (
          <div key={faq.q} className="faq-item">
            <h3>{faq.q}</h3>
            <p className="small">{faq.a}</p>
          </div>
        ))}
      </section>

      <section className="closing-cta">
        <p className="eyebrow">Prossimo passo</p>
        <h2>Una posizione vera, in 14 giorni.</h2>
        <p>
          Il Pilot è gratuito e non richiede carta: serve a verificare se la shortlist spiegata
          convince chi assume, non a farti firmare un contratto.
        </p>
        <Link to="/iscriviti" className="button button-large">
          Richiedi il Pilot
        </Link>
        <p className="small quiet" style={{ marginTop: "1rem" }}>
          Prezzi al netto di IVA. Condizioni complete nel contratto di servizio. Il matching per
          la selezione rientra nell&apos;Allegato III dell&apos;AI Act: vedi la documentazione
          fornita con il DPA.
        </p>
      </section>

      <style>{`
        .pricing-page { display: grid; gap: 3.5rem; padding: 1rem 0 2rem; }
        .price-grid { display: grid; gap: 1rem; grid-template-columns: repeat(auto-fit, minmax(15rem, 1fr)); }
        .price-card {
          display: flex; flex-direction: column; gap: 0.35rem;
          background: var(--surface); border: 1px solid var(--line);
          border-radius: 18px; padding: 1.4rem; box-shadow: var(--shadow);
        }
        .price-card-featured { border: 2px solid var(--forest); background: var(--forest); color: var(--surface); }
        .price-card-featured h2, .price-card-featured .price-amount { color: var(--surface); }
        .price-card-featured .price-cadence, .price-card-featured .price-pitch,
        .price-card-featured .price-list span { color: rgba(255, 253, 247, 0.78); }
        .price-card-featured .price-list svg { color: var(--lime); }
        .price-head { display: flex; align-items: center; justify-content: space-between; gap: 0.5rem; }
        .price-head h2 { font-family: var(--font-sans); font-size: 0.78rem; font-weight: 700; letter-spacing: 0.14em; text-transform: uppercase; margin: 0; }
        .price-badge { background: var(--lime); color: var(--forest); border-radius: 999px; padding: 0.15rem 0.5rem; font-size: 0.62rem; font-weight: 700; letter-spacing: 0.1em; text-transform: uppercase; }
        .price-amount { font-family: var(--font-serif); font-size: 2.3rem; font-weight: 600; letter-spacing: -0.03em; margin: 0.6rem 0 0; color: var(--ink); }
        .price-cadence { margin: 0; font-size: 0.78rem; color: var(--ink-soft); }
        .price-pitch { margin: 0.6rem 0 0.9rem; font-size: 0.88rem; line-height: 1.5; color: var(--ink-soft); }
        .price-list { list-style: none; padding: 0; margin: 0 0 1.3rem; display: grid; gap: 0.5rem; flex: 1; }
        .price-list li { display: flex; gap: 0.5rem; font-size: 0.84rem; line-height: 1.45; align-items: flex-start; }
        .price-list svg { flex: none; margin-top: 0.15rem; color: var(--forest); }
        .price-extras { display: grid; gap: 1rem; grid-template-columns: repeat(auto-fit, minmax(15rem, 1fr)); }
        .price-extra { border: 1px dashed var(--line-strong); border-radius: 16px; padding: 1.1rem 1.2rem; background: rgba(255, 255, 255, 0.35); }
        .price-extra h3 { margin: 0; font-family: var(--font-sans); font-size: 0.95rem; font-weight: 650; }
        .price-amount-sm { font-family: var(--font-serif); font-size: 1.5rem; font-weight: 600; margin: 0.35rem 0 0.1rem; color: var(--ink); }
        .price-table { width: 100%; min-width: 40rem; border-collapse: collapse; font-size: 0.84rem; }
        .price-table th { text-align: left; font-family: var(--font-sans); font-size: 0.72rem; letter-spacing: 0.1em; text-transform: uppercase; color: var(--ink-soft); border-bottom: 1px solid var(--line-strong); padding: 0.6rem 0.7rem; }
        .price-table td { border-top: 1px solid var(--line); padding: 0.65rem 0.7rem; vertical-align: top; }
        .faq-item { border-top: 1px solid var(--line); padding: 1rem 0; }
        .faq-item h3 { margin: 0 0 0.3rem; }
        .faq-item p { margin: 0; max-width: 52rem; }
      `}</style>
    </div>
  );
}
