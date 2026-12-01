import { Fragment } from "react";
import { ArrowRight, Check, Minus } from "lucide-react";
import { Link } from "react-router-dom";

interface Plan {
  name: string;
  price: string;
  cadence: string;
  annual: string;
  pitch: string;
  cta: string;
  highlight?: boolean;
  included: string[];
  excluded: string[];
}

const plans: Plan[] = [
  {
    name: "Pilot",
    price: "0 €",
    cadence: "per 14 giorni",
    annual: "nessuna carta richiesta",
    pitch: "Una posizione e una shortlist, per capire se il punteggio spiegato convince chi assume.",
    cta: "Richiedi il Pilot",
    included: [
      "1 posizione attiva",
      "10 candidati in shortlist",
      "5 run di matching al mese",
      "1 utente",
      "Verifica dell'azienda inclusa",
    ],
    excluded: [
      "Export CSV",
      "API e webhook",
      "Onboarding guidato",
      "Richieste di contatto oltre le 3 incluse",
    ],
  },
  {
    name: "Starter",
    price: "390 €",
    cadence: "al mese · IVA esclusa",
    annual: "3.900 €/anno · prezzo di lancio",
    pitch: "Per una PMI che assume 2-5 persone l'anno e vuole smettere di leggere CV a caso.",
    cta: "Scegli Starter",
    highlight: true,
    included: [
      "5 posizioni attive",
      "100 candidati per shortlist",
      "20 run di matching al mese",
      "40 richieste di contatto al mese",
      "3 utenti",
      "Export CSV della shortlist",
      "DPA e documentazione AI Act",
    ],
    excluded: [
      "API e webhook",
      "Account manager dedicato",
      "Contatti oltre il tetto: 8 € per richiesta",
    ],
  },
  {
    name: "Growth",
    price: "990 €",
    cadence: "al mese · IVA esclusa",
    annual: "9.900 €/anno · prezzo di lancio",
    pitch: "Per chi assume in continuo, con più sedi, più ruoli e più persone sul portale.",
    cta: "Scegli Growth",
    included: [
      "20 posizioni attive",
      "100 candidati per shortlist",
      "60 run di matching al mese",
      "150 richieste di contatto al mese",
      "10 utenti con ruoli",
      "Priorità nel calcolo delle run",
      "Storico completo delle run",
      "Onboarding guidato (1 ora)",
    ],
    excluded: [
      "API e webhook",
      "Account manager dedicato",
      "Contatti oltre il tetto: 6 € per richiesta",
    ],
  },
  {
    name: "Agency",
    price: "2.490 €",
    cadence: "al mese · IVA esclusa",
    annual: "24.900 €/anno · prezzo di lancio",
    pitch: "Per agenzie e RPO che lavorano su mandato per più aziende insieme.",
    cta: "Parla con noi",
    included: [
      "50 posizioni attive",
      "100 candidati per shortlist",
      "200 run di matching al mese",
      "500 richieste di contatto al mese",
      "Utenti senza tetto contrattuale",
      "API e webhook",
      "Shortlist co-brandizzata",
      "Account manager dedicato",
    ],
    excluded: [
      "Posizioni oltre le 50: su preventivo",
      "Contatti oltre il tetto: 5 € per richiesta",
    ],
  },
];

interface Group {
  group: string;
  rows: { label: string; values: (string | boolean)[] }[];
}

const comparison: Group[] = [
  {
    group: "Quanto puoi usarlo",
    rows: [
      { label: "Posizioni attive", values: ["1", "5", "20", "50"] },
      { label: "Candidati per shortlist", values: ["10", "100", "100", "100"] },
      { label: "Run di matching / mese", values: ["5", "20", "60", "200"] },
      { label: "Richieste di contatto / mese", values: ["3", "40", "150", "500"] },
      { label: "Costo del contatto oltre il tetto", values: ["bloccato", "8 €", "6 €", "5 €"] },
    ],
  },
  {
    group: "Quante persone",
    rows: [
      { label: "Utenti inclusi", values: ["1", "3", "10", "senza tetto"] },
      { label: "Ruoli e permessi", values: [false, false, true, true] },
    ],
  },
  {
    group: "Cosa esporti",
    rows: [
      { label: "Export CSV della shortlist", values: [false, true, true, true] },
      { label: "Storico completo delle run", values: [false, false, true, true] },
      { label: "API e webhook", values: [false, false, false, true] },
      { label: "Shortlist co-brandizzata", values: [false, false, false, true] },
    ],
  },
  {
    group: "Chi ti segue",
    rows: [
      { label: "Onboarding", values: ["self-service", "email", "1 ora", "dedicato"] },
      { label: "Account manager", values: [false, false, false, true] },
      { label: "Verifica azienda e audit delle decisioni", values: [true, true, true, true] },
      { label: "DPA e documentazione AI Act", values: [true, true, true, true] },
    ],
  },
  {
    group: "Cosa non c'è in nessun piano",
    rows: [
      { label: "Lettura dei CV privati", values: [false, false, false, false] },
      { label: "Vendita di candidati, contatti o shortlist", values: [false, false, false, false] },
      { label: "Invio automatico di messaggi ai candidati", values: [false, false, false, false] },
      { label: "Assunzione decisa dal software", values: [false, false, false, false] },
    ],
  },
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
      "Mappatura di più sedi e famiglie di ruolo sui filtri, con verifica dei requisiti obbligatori.",
  },
  {
    name: "Campus",
    price: "da 3.500 €",
    detail: "setup una tantum + 2.900 €/anno per atenei e ITS",
    copy:
      "Licenze per studenti, 500 profili attivi inclusi e 1.500 tailoring l'anno. Il setup copre DPIA, valutazione di conformità e documentazione tecnica.",
  },
];

const faqs = [
  {
    q: "Che differenza c'è rispetto a un job board?",
    a: "Un job board ti vende visibilità e ti lascia centinaia di candidature da leggere. Qui carichi la bozza dell'annuncio, correggi i requisiti estratti e ricevi una shortlist ordinata con il motivo di ogni posizione, senza aprire un CV privato.",
  },
  {
    q: "Come verificate un'azienda?",
    a: "Email confermata, dati aziendali e referente, poi approvazione manuale. Lo stato vive nel database, non nel token: finché non sei verificato ogni endpoint di matching risponde 403.",
  },
  {
    q: "Vediamo i CV dei candidati?",
    a: "No. Vedete una proiezione strutturata e pseudonima del profilo: ruoli, competenze, seniority, lingue, località e modalità. Nome ed email compaiono solo dopo che il candidato accetta la richiesta di contatto.",
  },
  {
    q: "Il punteggio lo decide un'AI?",
    a: "No. Il punteggio è deterministico con pesi dichiarati: competenze 35%, ruolo 25%, seniority 15%, località e modalità 10%, attività recente 10%, lingue 5%. L'AI serve solo a estrarre i requisiti dall'annuncio, e restano modificabili.",
  },
  {
    q: "Cosa succede quando supero un tetto?",
    a: "La richiesta si blocca e il portale dice quale limite è stato raggiunto. Nessuna fattura a sorpresa: per i contatti oltre il tetto serve un acquisto esplicito, al prezzo indicato nel piano.",
  },
  {
    q: "Si può disdire?",
    a: "Sì, con preavviso di 30 giorni dalla scadenza del periodo. I contratti annuali includono due mesi di servizio rispetto al mensile. Il Pilot non richiede carta e scade da solo.",
  },
];

function Cell({ value }: { value: string | boolean }) {
  if (value === true) {
    return (
      <span className="cell-yes" title="incluso">
        <Check size={17} aria-hidden />
        <span className="sr-only">incluso</span>
      </span>
    );
  }
  if (value === false) {
    return (
      <span className="cell-no" title="non incluso">
        <Minus size={17} aria-hidden />
        <span className="sr-only">non incluso</span>
      </span>
    );
  }
  return <span className="cell-text">{value}</span>;
}

export default function Pricing() {
  return (
    <div className="pricing-page">
      <section className="pricing-hero">
        <p className="eyebrow">Prezzi business · IVA esclusa</p>
        <h1>Quattro piani, con i tetti scritti.</h1>
        <p className="prose">
          Ogni piano dice quante posizioni, quante persone e quante run include, cosa è compreso
          nel prezzo e cosa non lo è. Quando un tetto viene raggiunto la richiesta si blocca: non
          parte nessuna fattura automatica. Verifica dell&apos;azienda, DPA e documentazione AI
          Act sono in tutti i piani. I prezzi sono quelli di lancio per i primi 10 clienti.
        </p>
        <div className="pricing-actions">
          <Link to="/iscriviti" className="button button-large">
            Inizia dal Pilot <ArrowRight size={16} />
          </Link>
          <a
            href="mailto:business@example.com?subject=Demo%20gratuita%20ApplyMe%20for%20Business"
            className="button button-secondary button-large"
          >
            Demo gratuita (30 min)
          </a>
          <Link to="/accedi" className="text-link">
            Hai già un account? Accedi
          </Link>
        </div>
      </section>

      <section className="price-grid" aria-label="Piani disponibili">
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
            <p className="price-annual">{plan.annual}</p>
            <p className="price-pitch">{plan.pitch}</p>

            <p className="list-title">Cosa hai</p>
            <ul className="price-list">
              {plan.included.map((point) => (
                <li key={point}>
                  <Check size={15} aria-hidden />
                  <span>{point}</span>
                </li>
              ))}
            </ul>

            <p className="list-title list-title-muted">Cosa non hai</p>
            <ul className="price-list price-list-muted">
              {plan.excluded.map((point) => (
                <li key={point}>
                  <Minus size={15} aria-hidden />
                  <span>{point}</span>
                </li>
              ))}
            </ul>

            <Link
              to="/iscriviti"
              className={
                plan.highlight
                  ? "button button-full button-large price-cta"
                  : "button button-secondary button-full price-cta"
              }
            >
              {plan.cta}
            </Link>
          </article>
        ))}
      </section>

      <section>
        <p className="eyebrow">Confronto</p>
        <h2>Cosa cambia, riga per riga</h2>
        <p className="prose">
          Le righe con la X sono cose che quel piano non include: non si attivano con
          l&apos;uso, servono a capire dove finisce il prezzo.
        </p>
        <div className="price-compare-mobile">
          {plans.map((plan, planIndex) => (
            <article key={plan.name} className="pcm-card">
              <h3>
                {plan.name} <span>{plan.price}</span>
              </h3>
              {comparison.slice(0, 4).map((group) => (
                <div key={group.group} className="pcm-group">
                  <p className="pcm-group-title">{group.group}</p>
                  <dl>
                    {group.rows.map((row) => (
                      <div key={`${plan.name}-${row.label}`} className="pcm-row">
                        <dt>{row.label}</dt>
                        <dd>
                          <Cell value={row.values[planIndex]} />
                        </dd>
                      </div>
                    ))}
                  </dl>
                </div>
              ))}
            </article>
          ))}
          <p className="pcm-note">
            Nessun piano include la lettura dei CV privati, la vendita di candidati o contatti,
            l&apos;invio automatico di messaggi ai candidati o un&apos;assunzione decisa dal
            software.
          </p>
        </div>
        <div className="price-table-wrap">
          <table className="price-table">
            <thead>
              <tr>
                <th scope="col">Funzione</th>
                {plans.map((plan) => (
                  <th key={plan.name} scope="col">
                    <span className="th-plan">{plan.name}</span>
                    <span className="th-price">{plan.price}</span>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {comparison.map((group) => (
                <Fragment key={group.group}>
                  <tr className="group-row">
                    <th scope="colgroup" colSpan={5}>
                      {group.group}
                    </th>
                  </tr>
                  {group.rows.map((row) => (
                    <tr key={`${group.group}-${row.label}`}>
                      <th scope="row">{row.label}</th>
                      {row.values.map((value, index) => (
                        <td key={`${row.label}-${index}`}>
                          <Cell value={value} />
                        </td>
                      ))}
                    </tr>
                  ))}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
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

      <section className="split-band">
        <div>
          <p className="eyebrow">Come si compra</p>
          <h2>Verifica, contratto, fattura.</h2>
          <p>
            Non c&apos;è un acquisto self-service immediato: prima verifichiamo l&apos;azienda,
            perché l&apos;accesso ai profili candidati è un accesso privilegiato. Dopo
            l&apos;approvazione ricevi contratto, DPA e credenziali del portale.
          </p>
        </div>
        <ul className="check-list">
          <li>
            <Check size={16} /> Fattura elettronica italiana o fattura UE con VIES.
          </li>
          <li>
            <Check size={16} /> Pagamento con carta, bonifico o SDD.
          </li>
          <li>
            <Check size={16} /> Prezzi bloccati 12 mesi sul piano annuale.
          </li>
        </ul>
      </section>

      <section>
        <p className="eyebrow">Domande frequenti</p>
        <h2>Le domande che ci fanno più spesso</h2>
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
          Il Pilot è gratuito, non richiede carta e include 10 candidati: serve a capire se la
          shortlist spiegata è utile al tuo modo di selezionare.
        </p>
        <Link to="/iscriviti" className="button button-large">
          Richiedi il Pilot
        </Link>
        <p className="small quiet closing-fineprint">
          Prezzi al netto di IVA. Condizioni complete nel contratto di servizio. Il matching per la
          selezione rientra nell&apos;Allegato III dell&apos;AI Act: la documentazione arriva con
          il DPA.
        </p>
      </section>

      <style>{`
        .pricing-page { display: grid; grid-template-columns: minmax(0, 1fr); gap: 3.5rem; width: min(1220px, calc(100% - 3rem)); margin: 0 auto; padding: 2.5rem 0 3rem; }
        .pricing-page > * { min-width: 0; }
        .pricing-hero { max-width: 58rem; }
        .pricing-actions { display: flex; gap: 0.9rem; flex-wrap: wrap; align-items: center; margin-top: 1.4rem; }

        .price-grid { display: grid; gap: 1rem; grid-template-columns: repeat(auto-fit, minmax(16rem, 1fr)); align-items: stretch; }
        .price-card {
          display: flex; flex-direction: column; gap: 0.2rem;
          background: var(--surface); border: 1px solid var(--line-strong);
          border-radius: 18px; padding: 1.5rem; box-shadow: var(--shadow);
        }
        .price-card-featured { border: 2px solid var(--forest); background: var(--forest); color: var(--surface); }
        .price-card-featured h2, .price-card-featured .price-amount { color: var(--surface); }
        .price-card-featured .price-cadence, .price-card-featured .price-annual,
        .price-card-featured .price-pitch, .price-card-featured .price-list span,
        .price-card-featured .list-title { color: rgba(255, 255, 255, 0.78); }
        .price-card-featured .price-list svg { color: var(--lime); }
        .price-card-featured .price-list-muted span, .price-card-featured .list-title-muted { color: rgba(255, 255, 255, 0.52); }
        .price-card-featured .price-list-muted svg { color: rgba(255, 255, 255, 0.5); }
        .price-head { display: flex; align-items: center; justify-content: space-between; gap: 0.5rem; }
        .price-head h2 { font-family: var(--font-sans); font-size: 0.8rem; font-weight: 700; letter-spacing: 0.14em; text-transform: uppercase; margin: 0; }
        .price-badge { background: var(--lime); color: var(--forest); border-radius: 999px; padding: 0.18rem 0.55rem; font-size: 0.62rem; font-weight: 700; letter-spacing: 0.1em; text-transform: uppercase; }
        .price-amount { font-family: var(--font-serif); font-size: 2.9rem; font-weight: 600; letter-spacing: -0.03em; margin: 0.8rem 0 0; color: var(--ink); line-height: 1; }
        .price-cadence { margin: 0.35rem 0 0; font-size: 0.8rem; color: var(--ink-soft); }
        .price-annual { margin: 0.1rem 0 0; font-size: 0.74rem; color: var(--ink-soft); }
        .price-pitch { margin: 0.9rem 0 1.1rem; font-size: 0.88rem; line-height: 1.5; color: var(--ink-soft); }
        .list-title { margin: 0 0 0.4rem; font-size: 0.66rem; font-weight: 700; letter-spacing: 0.12em; text-transform: uppercase; color: var(--forest); }
        .list-title-muted { margin-top: 1rem; color: var(--ink-soft); }
        .price-list { list-style: none; padding: 0; margin: 0; display: grid; gap: 0.45rem; }
        .price-list li { display: flex; gap: 0.5rem; font-size: 0.84rem; line-height: 1.45; align-items: flex-start; }
        .price-list svg { flex: none; margin-top: 0.15rem; color: var(--forest); }
        .price-list span { color: var(--ink); }
        .price-list-muted li { font-size: 0.8rem; }
        .price-list-muted svg { color: var(--ink-soft); }
        .price-list-muted span { color: var(--ink-soft); }
        .price-cta { margin-top: 1.4rem; }

        .price-compare-mobile { display: none; }
        .pcm-card { border: 1px solid var(--line-strong); border-radius: 16px; background: var(--surface); padding: 1.1rem 1.2rem; }
        .pcm-card h3 { display: flex; align-items: baseline; justify-content: space-between; gap: 0.6rem; margin: 0 0 0.6rem; font-family: var(--font-sans); font-size: 0.75rem; letter-spacing: 0.12em; text-transform: uppercase; }
        .pcm-card h3 span { font-family: var(--font-serif); font-size: 1.3rem; letter-spacing: -0.02em; text-transform: none; }
        .pcm-group + .pcm-group { margin-top: 0.8rem; }
        .pcm-group-title { margin: 0 0 0.2rem; font-size: 0.62rem; font-weight: 700; letter-spacing: 0.12em; text-transform: uppercase; color: var(--forest); }
        .pcm-group dl { margin: 0; }
        .pcm-row { display: flex; align-items: center; justify-content: space-between; gap: 1rem; padding: 0.4rem 0; border-top: 1px solid var(--line); font-size: 0.85rem; }
        .pcm-row dt { color: var(--ink-soft); }
        .pcm-row dd { margin: 0; font-weight: 600; }
        .pcm-note { margin: 0; font-size: 0.78rem; line-height: 1.5; color: var(--ink-soft); }
        .price-table-wrap { margin-top: 1.4rem; max-width: 100%; position: relative; overflow-x: auto; border: 1px solid var(--line-strong); border-radius: 16px; background: var(--surface); }
        .price-table { width: 100%; min-width: 46rem; border-collapse: collapse; font-size: 0.88rem; }
        .price-table thead th { position: sticky; top: 0; background: var(--surface); border-bottom: 1px solid var(--line-strong); padding: 0.9rem 1rem; text-align: center; vertical-align: bottom; }
        .price-table thead th:first-child { text-align: left; }
        .th-plan { display: block; font-family: var(--font-sans); font-size: 0.72rem; letter-spacing: 0.1em; text-transform: uppercase; color: var(--ink-soft); }
        .th-price { display: block; margin-top: 0.2rem; font-family: var(--font-serif); font-size: 1.15rem; letter-spacing: -0.02em; color: var(--ink); }
        .price-table th[scope="row"] { text-align: left; font-weight: 500; color: var(--ink); padding: 0.7rem 1rem; border-top: 1px solid var(--line); }
        .price-table td { padding: 0.7rem 1rem; border-top: 1px solid var(--line); text-align: center; }
        .price-table tbody tr:nth-child(even) td, .price-table tbody tr:nth-child(even) th[scope="row"] { background: color-mix(in oklab, var(--paper) 55%, var(--surface)); }
        .group-row th { background: var(--forest); color: var(--surface); font-family: var(--font-sans); font-size: 0.7rem; font-weight: 700; letter-spacing: 0.12em; text-transform: uppercase; padding: 0.55rem 1rem; border-top: 0; text-align: left; }
        .cell-yes { display: inline-flex; color: var(--forest); }
        .cell-no { display: inline-flex; color: var(--ink-soft); opacity: 0.6; }
        .cell-text { font-weight: 600; font-variant-numeric: tabular-nums; }

        .price-extras { display: grid; gap: 1rem; grid-template-columns: repeat(auto-fit, minmax(15rem, 1fr)); }
        .price-extra { border: 1px dashed var(--line-strong); border-radius: 16px; padding: 1.1rem 1.2rem; background: rgba(255, 255, 255, 0.4); }
        .price-extra h3 { margin: 0; font-family: var(--font-sans); font-size: 0.95rem; font-weight: 650; }
        .price-amount-sm { font-family: var(--font-serif); font-size: 1.5rem; font-weight: 600; margin: 0.35rem 0 0.1rem; color: var(--ink); }

        .faq-item { border-top: 1px solid var(--line); padding: 1rem 0; }
        .faq-item h3 { margin: 0 0 0.3rem; }
        .faq-item p { margin: 0; max-width: 52rem; }
        .closing-fineprint { margin-top: 1rem; }

        @media (max-width: 760px) {
          .price-amount { font-size: 2.4rem; }
          .price-card { padding: 1.2rem; }
          .price-table-wrap { display: none; }
          .price-compare-mobile { display: grid; gap: 0.9rem; margin-top: 1.2rem; }
        }
      `}</style>
    </div>
  );
}
