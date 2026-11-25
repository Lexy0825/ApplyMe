import { Check, Minus } from "lucide-react";
import { Link } from "react-router-dom";
import { buttonClass } from "../components/Button";
import { LegalPage } from "../components/LegalPage";

const plans = [
  {
    id: "free",
    name: "Free",
    price: "0 €",
    cadence: "per sempre",
    pitch: "Per capire se il metodo funziona su di te.",
    cta: "Crea l'account",
    to: "/iscriviti",
    highlight: false,
    points: [
      "1 CV importato dal PDF",
      "2 adattamenti al mese",
      "1 lettera al mese",
      "Diff delle modifiche spiegato",
      "10 candidature tracciate",
    ],
  },
  {
    id: "pass",
    name: "Pass 30 giorni",
    price: "7,90 €",
    cadence: "una volta, IVA inclusa",
    pitch: "La ricerca dura poche settimane: paghi quelle.",
    cta: "Attiva il Pass",
    to: "/iscriviti",
    highlight: true,
    points: [
      "25 adattamenti del CV",
      "10 lettere di presentazione",
      "Esportazione PDF illimitata",
      "Candidature tracciate illimitate",
      "Avviso settimanale sui nuovi annunci",
      "Non si rinnova: nessuna disdetta",
    ],
  },
  {
    id: "pro",
    name: "Pro",
    price: "14,90 €",
    cadence: "al mese, IVA inclusa",
    pitch: "Per chi cerca mentre lavora, per mesi.",
    cta: "Attiva Pro",
    to: "/iscriviti",
    highlight: false,
    points: [
      "100 adattamenti al mese (fair use)",
      "Lettere illimitate",
      "Versioni CV illimitate",
      "Avviso giornaliero sui nuovi annunci",
      "10 ricerche salvate",
      "Supporto prioritario entro 24h",
    ],
  },
  {
    id: "annual",
    name: "Pro annuale",
    price: "69 €",
    cadence: "all'anno, IVA inclusa",
    pitch: "Due mesi gratis rispetto al mensile.",
    cta: "Attiva l'annuale",
    to: "/iscriviti",
    highlight: false,
    points: [
      "Tutto ciò che include Pro",
      "5,75 € al mese di equivalente",
      "Rinnovo annuale, disdetta in 2 click",
      "Prezzo bloccato per 12 mesi",
    ],
  },
];

const oneOff = {
  name: "Pacchetto singolo",
  price: "2,90 €",
  detail: "una tantum, IVA inclusa · valido 14 giorni",
  copy:
    "Un annuncio, una candidatura: adattamento del CV, lettera e PDF. Per chi vuole provare il risultato senza abbonarsi.",
};

interface Row {
  label: string;
  values: (string | boolean)[];
}

const rows: Row[] = [
  { label: "CV importati dal PDF", values: ["1", "illimitati", "illimitati", "illimitati"] },
  { label: "Versioni del CV salvate", values: ["1", "10", "illimitate", "illimitate"] },
  { label: "Adattamenti del CV", values: ["2 / mese", "25 totali", "100 / mese", "100 / mese"] },
  { label: "Lettere di presentazione", values: ["1 / mese", "10 totali", "illimitate", "illimitate"] },
  { label: "Esportazione PDF", values: [false, true, true, true] },
  { label: "Diff con accetta/rifiuta per modifica", values: [true, true, true, true] },
  { label: "Annunci per ricerca", values: ["20", "40", "40", "40"] },
  { label: "Ricerche salvate", values: ["1", "3", "10", "10"] },
  { label: "Avvisi sui nuovi annunci", values: [false, "settimanale", "giornaliero", "giornaliero"] },
  { label: "Candidature tracciate", values: ["10", "illimitate", "illimitate", "illimitate"] },
  { label: "Stima salariale separata dal dato dichiarato", values: [true, true, true, true] },
  { label: "Esportazione e cancellazione dati (GDPR)", values: [true, true, true, true] },
  { label: "Supporto", values: ["community", "email 48h", "email 24h prioritaria", "email 24h prioritaria"] },
];

const faqs = [
  {
    q: "I prezzi includono l'IVA?",
    a: "Sì. Tutti i prezzi per le persone fisiche sono comprensivi di IVA al 22%. Per le aziende i prezzi del portale business sono al netto di IVA, con fattura elettronica.",
  },
  {
    q: "Il Pass si rinnova da solo?",
    a: "No. Il Pass copre 30 giorni e poi scade: non c'è rinnovo automatico né disdetta da ricordare. Se ti serve ancora lo riattivi quando vuoi.",
  },
  {
    q: "Come disdico Pro?",
    a: "Dalle impostazioni dell'account, in due click, oppure scrivendo all'assistenza. La disdetta ha effetto dalla scadenza del periodo già pagato, senza penali.",
  },
  {
    q: "Posso chiedere il rimborso?",
    a: "Da consumatore hai 14 giorni di recesso. Se hai già usato il servizio ti rimborsiamo al netto della parte erogata secondo l'art. 57 del Codice del Consumo.",
  },
  {
    q: "Cosa succede ai miei dati se smetto di pagare?",
    a: "CV, versioni e lettere restano nel tuo account: il piano gratuito limita quante operazioni nuove puoi fare, non cancella quello che hai già. Puoi esportare o cancellare tutto quando vuoi.",
  },
  {
    q: "Posso usarlo per candidarmi a decine di annunci al giorno?",
    a: "No, e non è il prodotto. ApplyMe serve a fare poche candidature fatte bene, con un CV coerente con l'annuncio. Il fair use di 100 adattamenti al mese è ampiamente sopra una ricerca seria.",
  },
  {
    q: "Perché costa così poco?",
    a: "Perché il costo di calcolo di un adattamento è di pochi centesimi: non ho motivo di farlo pagare 40 €. I prezzi che vedi sono di lancio per i primi 100 account e restano bloccati per chi si iscrive ora. Il servizio che si paga di più è il mio tempo, non il software: se vuoi che segua io ogni candidatura la chiamata è gratuita e ne parliamo.",
  },
  {
    q: "Chi genera i testi: posso fidarmi?",
    a: "I testi sono proposti da un modello linguistico e vanno riletti: nessuna modifica entra nel CV senza la tua approvazione e nessuna candidatura parte senza il tuo comando. Vedi Trasparenza AI.",
  },
];

function Cell({ value }: { value: string | boolean }) {
  if (value === true) {
    return (
      <span className="inline-flex items-center gap-1.5 text-verified">
        <Check size={16} aria-hidden />
        <span className="sr-only">incluso</span>
      </span>
    );
  }
  if (value === false) {
    return (
      <span className="inline-flex items-center gap-1.5 text-ink-soft/50">
        <Minus size={16} aria-hidden />
        <span className="sr-only">non incluso</span>
      </span>
    );
  }
  return <span className="text-ink">{value}</span>;
}

export default function Prezzi() {
  return (
    <LegalPage
      title="Prezzi"
      updated="18 novembre 2026"
      intro={
        <>
          Paghi il tempo che serve alla ricerca, non un abbonamento infinito. Tutto ciò che
          vedi include il diff delle modifiche, la provenienza di ogni dato e i tuoi diritti
          sui dati: non sono optional a pagamento.
        </>
      }
    >
      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {plans.map((plan) => (
          <article
            key={plan.id}
            className={
              plan.highlight
                ? "flex flex-col rounded-2xl border-2 border-ink bg-ink p-5 text-paper"
                : "flex flex-col rounded-2xl border border-rule bg-surface p-5"
            }
          >
            <div className="flex items-center justify-between gap-2">
              <h2
                className={
                  plan.highlight
                    ? "!mt-0 !text-[13px] !font-semibold uppercase !tracking-[0.18em] !text-paper/70"
                    : "!mt-0 !text-[13px] !font-semibold uppercase !tracking-[0.18em] !text-ink-soft"
                }
              >
                {plan.name}
              </h2>
              {plan.highlight ? (
                <span className="rounded-full bg-marker px-2 py-0.5 text-[10px] font-bold uppercase tracking-[0.12em] text-ink">
                  consigliato
                </span>
              ) : null}
            </div>
            <p
              className={
                plan.highlight
                  ? "mt-4 font-serif text-[34px] font-semibold leading-none tracking-[-0.03em] text-paper"
                  : "mt-4 font-serif text-[34px] font-semibold leading-none tracking-[-0.03em] text-ink"
              }
            >
              {plan.price}
            </p>
            <p className={plan.highlight ? "mt-1 text-[12px] text-paper/60" : "mt-1 text-[12px] text-ink-soft"}>
              {plan.cadence}
            </p>
            <p className={plan.highlight ? "mt-3 text-[13px] leading-snug text-paper/80" : "mt-3 text-[13px] leading-snug text-ink-soft"}>
              {plan.pitch}
            </p>
            <ul className="mt-4 flex-1 space-y-2 text-[13px] leading-snug">
              {plan.points.map((point) => (
                <li key={point} className="flex gap-2">
                  <Check
                    size={15}
                    aria-hidden
                    className={plan.highlight ? "mt-0.5 shrink-0 text-marker" : "mt-0.5 shrink-0 text-verified"}
                  />
                  <span className={plan.highlight ? "text-paper/85" : "text-ink-soft"}>{point}</span>
                </li>
              ))}
            </ul>
            <Link
              to={plan.to}
              className={buttonClass({
                variant: plan.highlight ? "inverse" : "primary",
                className: "mt-5 h-11 w-full justify-center text-[14px]",
              })}
            >
              {plan.cta}
            </Link>
          </article>
        ))}
      </section>

      <section className="rounded-2xl border-2 border-pop bg-pop-soft p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="max-w-[56ch]">
            <h2 className="!mt-0 !text-[15px] !font-semibold text-ink">
              Chiamata gratuita di 20 minuti
            </h2>
            <p className="mt-1.5 text-[13px] leading-relaxed text-ink-soft">
              Mandi il CV e un annuncio che ti interessa. In call ti mostro dal vivo cosa
              cambierebbe ApplyMe su quel CV, riga per riga, con il motivo di ogni modifica. Se
              il risultato non ti convince non spendi niente e non ti chiedo altro.
            </p>
          </div>
          <a
            href="mailto:demo@example.com?subject=Chiamata%20gratuita%20ApplyMe"
            className={buttonClass({ className: "h-11 shrink-0 px-5 text-[14px]" })}
          >
            Prenota la call
          </a>
        </div>
      </section>

      <section className="rounded-2xl border border-dashed border-rule-strong bg-paper p-5">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 className="!mt-0 !text-[15px] !font-semibold text-ink">{oneOff.name}</h2>
          <p className="font-serif text-[24px] font-semibold tracking-[-0.02em] text-ink">
            {oneOff.price}
          </p>
        </div>
        <p className="mt-1 text-[12px] text-ink-soft">{oneOff.detail}</p>
        <p className="mt-2 max-w-[62ch] text-[13px] leading-relaxed text-ink-soft">{oneOff.copy}</p>
        <Link
          to="/iscriviti"
          className={buttonClass({ variant: "secondary", className: "mt-4 h-10 px-4 text-[13px]" })}
        >
          Prova un pacchetto
        </Link>
      </section>

      <h2>Confronto completo</h2>
      <div className="overflow-x-auto">
        <table className="min-w-[640px]">
          <thead>
            <tr>
              <th>Funzione</th>
              <th>Free</th>
              <th>Pass</th>
              <th>Pro</th>
              <th>Annuale</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.label}>
                <td className="text-ink">{row.label}</td>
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

      <h2>Come si paga</h2>
      <ul>
        <li>Carta di credito o debito tramite fornitore di pagamenti certificato. Non conserviamo i dati della carta.</li>
        <li>Fattura o ricevuta automatica via email a ogni addebito.</li>
        <li>Nessun costo di attivazione, nessun costo nascosto, nessun acquisto minimo.</li>
        <li>Puoi esportare tutti i tuoi dati o cancellare l&apos;account in qualsiasi momento.</li>
      </ul>

      <h2>Aziende</h2>
      <p>
        Il recruiting ha un catalogo separato, con verifica dell&apos;azienda, shortlist
        spiegate e nessun accesso ai CV privati:{" "}
        <strong>Pilot gratuito 14 giorni, poi da 390 €/mese</strong>. I dettagli sono nel
        portale business.
      </p>

      <h2>Domande frequenti</h2>
      {faqs.map((faq) => (
        <div key={faq.q}>
          <h3>{faq.q}</h3>
          <p>{faq.a}</p>
        </div>
      ))}

      <h2>Note</h2>
      <p>
        Prezzi in euro. Per i consumatori IVA al 22% inclusa; per le aziende imponibile + IVA.
        I limiti di &quot;fair use&quot; servono a evitare abusi automatici e non colpiscono un
        uso personale intenso. Le condizioni complete sono nei{" "}
        <a href="/termini">termini di servizio</a>. Questa pagina è un catalogo commerciale:
        l&apos;attivazione del pagamento richiede un account confermato.
      </p>
    </LegalPage>
  );
}
