import { Check, Clock } from "lucide-react";
import { Link } from "react-router-dom";
import { Badge } from "../components/Badge";
import { ComingSoonTools } from "../components/ComingSoon";
import { buttonClass } from "../components/Button";
import { LegalPage } from "../components/LegalPage";
import { WaitlistForm } from "../components/WaitlistForm";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { BILLING_ENABLED } from "../lib/flags";
import { LEGAL_UPDATED } from "../lib/legal";
import {
  USAGE_KINDS,
  USAGE_LABELS,
  findUsage,
  formatResetDate,
  usageNoun,
  type UsageResponse,
} from "../lib/usage";
import useAsync from "../lib/useAsync";

/** Cosa fa davvero la beta, senza promesse su cose che non esistono. */
const included = [
  "Import del CV dal PDF, con la provenienza di ogni dato estratto",
  "Ricerca annunci dalle fonti pubbliche e punteggio di affinità spiegato",
  "Adattamento del CV con diff: accetti o rifiuti ogni singola modifica",
  "Lettera di presentazione modificabile e PDF di CV e lettera",
  "Invio della candidatura solo con un tuo comando esplicito",
  "Esportazione e cancellazione completa dei dati dalle impostazioni",
];

/** Anteprima: nessun prezzo, nessuna data, nessuna promessa. */
const proPreview = [
  "Più operazioni al mese rispetto alla beta",
  "Nessuna funzione che oggi manca alla beta viene promessa qui",
];

const faqs = [
  {
    q: "Quanto costa ApplyMe adesso?",
    a: "Niente. Durante la beta il servizio è gratuito e non chiediamo una carta di credito. Non ci sono abbonamenti attivi, quindi non c'è nulla da disdire.",
  },
  {
    q: "Ci sono limiti di utilizzo?",
    a: "Sì: la beta ha un tetto mensile per profilo importato, ricerca, adattamento del CV, lettera e invio, più un tetto giornaliero sugli ultimi tre. Servono a tenere il servizio sostenibile e a evitare abusi automatici. I numeri esatti sono in Impostazioni → Utilizzo, insieme alla data in cui il contatore si azzera.",
  },
  {
    q: "Esiste un piano a pagamento?",
    a: "Non ancora. Stiamo lavorando a un piano Pro, ma non ha un prezzo, non si può acquistare e non è prenotabile. Quando esisterà lo scriveremo in questa pagina con prezzo, condizioni e diritto di recesso.",
  },
  {
    q: "Cosa succede quando raggiungo un limite?",
    a: "Il pulsante dell'operazione si disattiva e ti diciamo quando il contatore riparte. Il lavoro già fatto (CV, versioni, lettere, candidature) resta nel tuo account: il limite blocca le operazioni nuove, non cancella niente.",
  },
  {
    q: "Posso creare più account per avere più utilizzi?",
    a: "No. I limiti sono per persona: aprire account multipli per aggirarli è vietato dai termini di servizio e possiamo sospendere gli account coinvolti.",
  },
  {
    q: "Cosa succede ai miei dati se smetto di usare ApplyMe?",
    a: "Restano tuoi. Puoi scaricarli in JSON o cancellare account e dati dalle impostazioni, senza scrivere all'assistenza. La cancellazione elimina anche i PDF caricati.",
  },
  {
    q: "I testi sono generati dall'AI: posso fidarmi?",
    a: "Sono proposte: il modello può sbagliare nomi, ruoli o tono. Nessuna modifica entra nel CV senza la tua approvazione e nessuna email parte senza il tuo comando. Rileggi sempre prima di inviare: vedi Trasparenza AI.",
  },
  {
    q: "Ci sono rimborsi?",
    a: "Non ci sono pagamenti, quindi non c'è nulla da rimborsare. Se in futuro attiveremo un piano a pagamento, il diritto di recesso di 14 giorni per i consumatori sarà descritto nei termini e applicato.",
  },
  {
    q: "Come segnalo un problema o un prezzo poco chiaro?",
    a: "Dal pulsante «Segnala un problema» in fondo alle pagine dell'app: arriva a noi con la pagina di provenienza. Le risposte non sono automatiche, ma le leggiamo.",
  },
];

export default function Prezzi() {
  const { user } = useAuth();
  const { data: usage } = useAsync<UsageResponse | null>("usage:pricing", async () => {
    if (!user) return null;
    try {
      return await api.getUsage();
    } catch {
      // La pagina prezzi resta leggibile anche senza backend: testo generico.
      return null;
    }
  });

  const resetsAt = usage?.period.resets_at ?? "";
  const resetLabel = formatResetDate(resetsAt);

  return (
    <LegalPage
      title="Prezzi"
      updated={LEGAL_UPDATED}
      intro={
        <>
          ApplyMe è in beta e in questa fase è gratuito. Questa pagina dice cosa puoi fare
          oggi, quali limiti ci sono e cosa non esiste ancora: nessun prezzo inventato e
          nessuna promessa su funzioni future.
        </>
      }
    >
      <section className="grid gap-4 sm:grid-cols-2">
        <article className="flex flex-col rounded-2xl border-2 border-ink bg-ink p-5 text-paper">
          <div className="flex items-center justify-between gap-2">
            <h2 className="!mt-0 !text-[13px] !font-semibold uppercase !tracking-[0.18em] !text-paper/70">
              Beta gratuita
            </h2>
            <Badge tone="marker">piano attuale</Badge>
          </div>
          <p className="mt-4 font-serif text-[34px] font-semibold leading-none tracking-[-0.03em] text-paper">
            0 €
          </p>
          <p className="mt-1 text-[12px] text-paper/60">nessun pagamento, nessuna carta</p>
          <p className="mt-3 text-[13px] leading-snug text-paper/80">
            Tutte le funzioni disponibili oggi, con un tetto mensile per operazione.
          </p>
          <ul className="mt-4 flex-1 space-y-2 text-[13px] leading-snug">
            {included.slice(0, 4).map((point) => (
              <li key={point} className="flex gap-2">
                <Check size={15} aria-hidden className="mt-0.5 shrink-0 text-marker" />
                <span className="text-paper/85">{point}</span>
              </li>
            ))}
          </ul>
          <Link
            to={user ? "/ricerca" : "/iscriviti"}
            className={buttonClass({
              variant: "inverse",
              className: "mt-5 h-11 w-full justify-center text-[14px]",
            })}
          >
            {user ? "Vai alla ricerca" : "Crea l'account"}
          </Link>
        </article>

        <article className="flex flex-col rounded-2xl border border-dashed border-rule-strong bg-paper p-5">
          <div className="flex items-center justify-between gap-2">
            <h2 className="!mt-0 !text-[13px] !font-semibold uppercase !tracking-[0.18em] !text-ink-soft">
              Piano Pro in arrivo
            </h2>
            <Badge tone="neutral">anteprima</Badge>
          </div>
          <p className="mt-4 flex items-baseline gap-2 font-serif text-[30px] font-semibold leading-none tracking-[-0.03em] text-ink-soft">
            <Clock size={22} aria-hidden />
            Non disponibile
          </p>
          <p className="mt-1 text-[12px] text-ink-soft">
            nessun prezzo definito · non acquistabile
          </p>
          <p className="mt-3 text-[13px] leading-snug text-ink-soft">
            Stiamo valutando un piano a pagamento per chi cerca lavoro per molti mesi. Non
            possiamo ancora dire quanto costerà né cosa includerà.
          </p>
          <ul className="mt-4 flex-1 space-y-2 text-[13px] leading-snug">
            {proPreview.map((point) => (
              <li key={point} className="flex gap-2">
                <span aria-hidden className="mt-[7px] size-1.5 shrink-0 rounded-full bg-rule-strong" />
                <span className="text-ink-soft">{point}</span>
              </li>
            ))}
          </ul>
          <p className="mt-5 text-[12px] leading-relaxed text-ink-soft">
            Non c&apos;è una lista di attesa per il piano Pro: quando esisterà lo troverai qui,
            con prezzo e condizioni prima di qualsiasi pagamento.
          </p>
        </article>
      </section>

      {BILLING_ENABLED ? (
        <section aria-labelledby="piani-pagamento" className="rounded-2xl border border-rule bg-surface p-5">
          <h2 id="piani-pagamento" className="!mt-0 !text-[15px] !font-semibold text-ink">
            Piani a pagamento
          </h2>
          <p className="mt-1.5 text-[13px] leading-relaxed text-ink-soft">
            Attivazione in corso. Questa sezione compare solo quando la vendita è abilitata
            nell&apos;ambiente: i prezzi saranno pubblicati qui prima di poter acquistare.
          </p>
        </section>
      ) : null}

      <h2>I limiti della beta</h2>
      {usage ? (
        <>
          <p>
            Questi sono i limiti attivi sul tuo account
            {usage.plan ? ` (piano ${usage.plan})` : ""}
            {resetLabel ? `, con azzeramento il ${resetLabel}` : ""}. Li trovi sempre anche in{" "}
            <Link to="/impostazioni">Impostazioni → Utilizzo</Link>.
          </p>
          <div className="overflow-x-auto">
            <table className="min-w-[420px]">
              <thead>
                <tr>
                  <th>Operazione</th>
                  <th>Al mese</th>
                  <th>Al giorno</th>
                </tr>
              </thead>
              <tbody>
                {USAGE_KINDS.map((kind) => {
                  const item = findUsage(usage, kind);
                  if (!item) return null;
                  return (
                    <tr key={kind}>
                      <td className="text-ink">{USAGE_LABELS[kind]}</td>
                      <td>{item.limit > 0 ? item.limit : "nessun tetto"}</td>
                      <td>{item.daily_limit > 0 ? item.daily_limit : "—"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      ) : (
        <p>
          La beta ha un limite mensile per ogni tipo di operazione — profilo importato,
          ricerca, adattamento del CV, lettera, invio — e un tetto giornaliero sulle
          operazioni più costose. I numeri esatti dipendono dal tuo account: dopo
          l&apos;accesso li trovi in <Link to="/impostazioni">Impostazioni → Utilizzo</Link>,
          con la data in cui il contatore si azzera. Quando un limite è raggiunto il pulsante
          si disattiva e ti diciamo quando riparte: nessun lavoro già fatto viene cancellato.
        </p>
      )}

      <h2>Cosa include la beta</h2>
      <ul>
        {included.map((point) => (
          <li key={point}>{point}</li>
        ))}
      </ul>

      <h2>In arrivo</h2>
      <p>
        Colloquio simulato in testo, coach stipendio e analisi del portfolio non sono
        ancora disponibili: non hanno una data, non si possono attivare e non consumano
        crediti finché non arrivano.
      </p>
      <ComingSoonTools className="mt-3" />

      <WaitlistForm />

      <h2>Aziende</h2>
      <p>
        ApplyMe è pensato per chi cerca lavoro. Non esiste un portale business, non vendiamo
        accesso ai CV e non abbiamo un catalogo per i recruiter: se in futuro cambierà, sarà
        una pagina separata e non toccherà i dati del tuo account.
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
        Questa pagina descrive lo stato attuale del servizio: nessun prezzo è pubblicato
        perché nulla è in vendita. Le condizioni complete sono nei{" "}
        <Link to="/termini">termini di servizio</Link>; il trattamento dei dati è
        nell&apos;<Link to="/privacy">informativa privacy</Link>.
        {usage
          ? ` Contatori letti ora dal tuo account: ${USAGE_KINDS.map((kind) => {
              const item = findUsage(usage, kind);
              return item
                ? `${item.used}/${item.limit > 0 ? item.limit : "∞"} ${usageNoun(kind, item.limit || item.used)}`
                : null;
            })
              .filter(Boolean)
              .join(", ")}.`
          : ""}
      </p>
    </LegalPage>
  );
}
