import { ArrowRight } from "lucide-react";
import { Link } from "react-router-dom";
import { PLANS as plans, ROW_LABELS, type Plan } from "../config/plans";

function PlanCard({ plan }: { plan: Plan }) {
  const featured = Boolean(plan.highlight);

  return (
    <article className={featured ? "plan-card plan-card-featured" : "plan-card"}>
      <div className="plan-head">
        <h2>{plan.name}</h2>
        {featured ? <span className="plan-badge">Consigliato</span> : null}
      </div>
      <p className="plan-target">{plan.target}</p>
      <p className={plan.price.length > 6 ? "plan-price plan-price-text" : "plan-price"}>
        {plan.price}
      </p>
      <p className="plan-cadence">{plan.cadence}</p>
      <p className="plan-summary">{plan.summary}</p>

      <dl className="plan-limits">
        {ROW_LABELS.map((label, index) => (
          <div key={label} className="plan-limit">
            <dt>{label}</dt>
            <dd>{plan.limits[index]}</dd>
          </div>
        ))}
      </dl>

      {plan.to.startsWith("mailto:") ? (
        <a href={plan.to} className="button button-secondary button-full plan-cta">
          {plan.cta}
        </a>
      ) : (
        <Link to={plan.to} className="button button-full plan-cta">
          {plan.cta}
        </Link>
      )}
    </article>
  );
}

const steps = [
  {
    n: "01",
    title: "Demo di 30 minuti",
    copy: "Vediamo una posizione vera e la shortlist spiegata, con i tuoi requisiti.",
  },
  {
    n: "02",
    title: "Verifica dell'azienda",
    copy: "Ragione sociale, referente e dati fiscali controllati prima di aprire il portale.",
  },
  {
    n: "03",
    title: "Piano e limiti",
    copy: "Scegli il piano in base al volume di selezione. Se cresce, si cambia senza ripartire da zero.",
  },
];

const faqs = [
  {
    q: "Il prezzo dipende dal numero di utenti?",
    a: "No. Il piano si misura sul lavoro di selezione: posizioni aperte, candidature analizzabili in ogni run, run di matching e richieste di contatto. I recruiter sono una delle voci, non il metro del prezzo: cinque recruiter che guardano le stesse dieci posizioni non costano come dieci posizioni in più.",
  },
  {
    q: "Cosa succede quando raggiungo un limite?",
    a: "I tetti sono scritti nel contratto e valgono per il periodo di fatturazione. Quando un piano non basta si passa al successivo o si concordano limiti nuovi: non parte nessuna fattura automatica.",
  },
  {
    q: "I limiti si possono cambiare?",
    a: "Sì. I valori dei piani sono il punto di partenza commerciale, non un tetto tecnico: si possono rivedere al rinnovo, in su o in giù, in base all'uso reale.",
  },
  {
    q: "Vediamo i CV dei candidati?",
    a: "No. Il portale mostra una proiezione consensuale e pseudonima del profilo. Nome ed email compaiono solo dopo che la persona accetta la richiesta di contatto.",
  },
  {
    q: "Come si attiva un piano?",
    a: "Dopo la verifica dell'azienda ricevi contratto, informativa sul trattamento dei dati e credenziali del portale. Il pagamento è mensile o annuale, con fattura elettronica italiana o fattura UE.",
  },
];

export default function Pricing() {
  return (
    <div className="pricing-page">
      <section className="pricing-hero">
        <p className="eyebrow">Prezzi per le aziende · IVA esclusa</p>
        <h1>Il prezzo segue il volume di selezione.</h1>
        <p className="prose">
          Quattro piani che cambiano per posizioni aperte, candidature analizzabili in ogni run,
          run di matching, richieste di contatto e recruiter. Non si paga per il numero di persone
          che aprono il portale: si paga per il lavoro di selezione che la piattaforma fa.
        </p>
        <div className="pricing-actions">
          <Link to="/iscriviti" className="button button-large">
            Richiedi accesso <ArrowRight size={16} />
          </Link>
          <a
            href="mailto:business@example.com?subject=Demo%20ApplyMe%20for%20Business"
            className="button button-secondary button-large"
          >
            Prenota una demo
          </a>
        </div>
      </section>

      <section aria-label="Piani disponibili">
        <div className="plan-grid">
          {plans.map((plan) => (
            <PlanCard key={plan.id} plan={plan} />
          ))}
        </div>
        <div className="plan-foot">
          <p className="plan-note">
            I limiti valgono per il periodo di fatturazione e sono quelli scritti sull&apos;account
            all&apos;attivazione. I valori qui sopra sono il punto di partenza commerciale, non un
            tetto tecnico: si rivedono con l&apos;uso reale, senza costi nascosti.
          </p>
        </div>
      </section>

      <section className="compare-section">
        <p className="eyebrow">Confronto</p>
        <h2>Cosa cambia, riga per riga</h2>
        <div className="compare-wrap">
          <table className="price-table">
            <thead>
              <tr>
                <th scope="col">Dimensione</th>
                {plans.map((plan) => (
                  <th key={plan.id} scope="col">
                    <span className="th-plan">{plan.name}</span>
                    <span className="th-price">{plan.price}</span>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {ROW_LABELS.map((label, index) => (
                <tr key={label}>
                  <th scope="row">{label}</th>
                  {plans.map((plan) => (
                    <td key={`${plan.id}-${label}`}>{plan.limits[index]}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <p className="eyebrow">Come si attiva</p>
        <h2>Tre passaggi, nessun acquisto automatico.</h2>
        <div className="how-grid">
          {steps.map((step) => (
            <article key={step.n} className="how-step">
              <span>{step.n}</span>
              <h3>{step.title}</h3>
              <p>{step.copy}</p>
            </article>
          ))}
        </div>
      </section>

      <section>
        <p className="eyebrow">Domande frequenti</p>
        <h2>Le domande che ci fanno più spesso</h2>
        <div className="faq-list">
          {faqs.map((faq) => (
            <div key={faq.q} className="faq-item">
              <h3>{faq.q}</h3>
              <p>{faq.a}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="plan-closing">
        <h2>Una posizione vera, prima di decidere.</h2>
        <p>
          La demo usa i tuoi requisiti e mostra la shortlist con il motivo di ogni posizione. Da lì
          scegli il piano: Starter, Professional, Business o un contratto Enterprise.
        </p>
        <Link to="/iscriviti" className="button button-large">
          Inizia la verifica <ArrowRight size={16} />
        </Link>
      </section>

      <style>{`
        .pricing-page { display: grid; gap: 3.25rem; width: min(1180px, calc(100% - 3rem)); margin: 0 auto; padding: 2.75rem 0 3.5rem; }
        .pricing-page > * { min-width: 0; }
        .pricing-hero { max-width: 46rem; }
        .pricing-hero h1 { font-size: clamp(2.2rem, 4.4vw, 3.6rem); margin-bottom: 0.95rem; }
        .pricing-hero .prose { max-width: 44rem; }
        .pricing-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 0.75rem; margin-top: 1.5rem; }

        .plan-grid { display: grid; gap: 0.9rem; grid-template-columns: repeat(4, minmax(0, 1fr)); align-items: stretch; }
        .plan-card { display: flex; flex-direction: column; padding: 1.35rem 1.3rem 1.4rem; border: 1px solid var(--line); border-radius: 16px; background: var(--surface); }
        .plan-card-featured { border-color: var(--forest); background: var(--forest); color: var(--surface); }
        .plan-head { display: flex; align-items: center; justify-content: space-between; gap: 0.5rem; min-height: 1.35rem; }
        .plan-head h2 { margin: 0; font-family: var(--font-sans); font-size: 0.78rem; font-weight: 700; letter-spacing: 0.13em; text-transform: uppercase; }
        .plan-badge { border-radius: 999px; padding: 0.16rem 0.5rem; background: var(--lime); color: var(--forest); font-size: 0.58rem; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; }
        .plan-target { margin: 0.9rem 0 0; font-size: 0.72rem; color: var(--ink-soft); }
        /* Stessa altezza per tutti i prezzi: "Su preventivo" è più piccolo e spostava le righe. */
        .plan-price { display: flex; align-items: flex-end; min-height: 2.5rem; margin: 0.3rem 0 0; font-family: var(--font-serif); font-size: 2.5rem; font-weight: 600; letter-spacing: -0.035em; line-height: 1; font-variant-numeric: tabular-nums; }
        .plan-price-text { font-size: 1.5rem; letter-spacing: -0.02em; }
        .plan-cadence { margin: 0.4rem 0 0; font-size: 0.72rem; color: var(--ink-soft); }
        .plan-summary { margin: 0.9rem 0 1.1rem; font-size: 0.82rem; line-height: 1.5; color: var(--ink-soft); min-height: 4.2rem; }
        .plan-limits { display: grid; margin: 0 0 1.3rem; padding: 0; }
        .plan-limit { display: flex; align-items: baseline; justify-content: space-between; gap: 0.75rem; padding: 0.5rem 0; border-top: 1px solid var(--line); font-size: 0.78rem; }
        .plan-limit dt { color: var(--ink-soft); }
        .plan-limit dd { margin: 0; font-weight: 650; text-align: right; font-variant-numeric: tabular-nums; }
        .plan-cta { margin-top: auto; }

        .plan-card-featured .plan-cadence,
        .plan-card-featured .plan-summary,
        .plan-card-featured .plan-limit dt { color: var(--on-dark-soft); }
        .plan-card-featured .plan-limit { border-color: rgba(255, 255, 255, 0.16); }
        .plan-card-featured .plan-limit dd { color: var(--surface); }
        .plan-card-featured .button { background: var(--surface); border-color: var(--surface); color: var(--forest); }
        .plan-card-featured .button:hover { background: var(--lime); border-color: var(--lime); color: var(--forest); }

        .plan-foot { margin-top: 1.25rem; padding-top: 0.9rem; border-top: 1px solid var(--line); }
        .plan-note { margin: 0; max-width: 72ch; font-size: 0.8rem; line-height: 1.5; color: var(--ink-soft); }

        .compare-wrap { margin-top: 1.2rem; overflow-x: auto; border: 1px solid var(--line); border-radius: 16px; background: var(--surface); }
        .price-table { width: 100%; min-width: 42rem; border-collapse: collapse; font-size: 0.84rem; }
        .price-table thead th { padding: 0.85rem 1rem; border-bottom: 1px solid var(--line-strong); text-align: center; vertical-align: bottom; }
        .price-table thead th:first-child { text-align: left; }
        .th-plan { display: block; font-size: 0.68rem; font-weight: 700; letter-spacing: 0.1em; text-transform: uppercase; color: var(--ink-soft); }
        .th-price { display: block; margin-top: 0.15rem; font-family: var(--font-serif); font-size: 1.05rem; letter-spacing: -0.02em; color: var(--ink); }
        .price-table tbody th { padding: 0.7rem 1rem; border-top: 1px solid var(--line); text-align: left; font-weight: 500; color: var(--ink-soft); }
        .price-table tbody td { padding: 0.7rem 1rem; border-top: 1px solid var(--line); text-align: center; font-weight: 600; font-variant-numeric: tabular-nums; }
        .price-table tbody tr:first-child th,
        .price-table tbody tr:first-child td { border-top: 0; }

        .how-grid { display: grid; gap: 1rem; margin-top: 1.2rem; grid-template-columns: repeat(3, minmax(0, 1fr)); }
        .how-step { border-top: 2px solid var(--forest); padding-top: 0.9rem; }
        .how-step span { font-size: 0.66rem; font-weight: 700; letter-spacing: 0.12em; color: var(--ink-soft); }
        .how-step h3 { margin: 0.35rem 0 0.3rem; font-size: 0.95rem; }
        .how-step p { margin: 0; font-size: 0.82rem; line-height: 1.5; color: var(--ink-soft); }

        .faq-list { margin-top: 1.75rem; }
        .faq-item { padding: 1rem 0; border-top: 1px solid var(--line); }
        .faq-item h3 { margin: 0 0 0.3rem; font-size: 0.95rem; }
        .faq-item p { margin: 0; max-width: 52rem; font-size: 0.85rem; color: var(--ink-soft); }

        .plan-closing { border: 1px solid var(--line); border-radius: 16px; background: var(--surface); padding: clamp(1.6rem, 4vw, 2.4rem); }
        .plan-closing h2 { max-width: 26rem; }
        .plan-closing p { max-width: 40rem; margin-bottom: 0; font-size: 0.88rem; color: var(--ink-soft); }
        .plan-closing .button { margin-top: 1.2rem; }

        @media (max-width: 1080px) {
          .plan-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
          .plan-summary { min-height: 0; }
        }

        @media (max-width: 760px) {
          .plan-grid, .how-grid { grid-template-columns: 1fr; }
          .plan-price { font-size: 2.2rem; }
          .plan-price-text { font-size: 1.35rem; }
          /* Le card elencano già ogni limite: la tabella qui sarebbe solo un titolo vuoto. */
          .compare-section { display: none; }
        }
      `}</style>
    </div>
  );
}
