import { Check, Info, Minus } from "lucide-react";
import { Link } from "react-router-dom";
import { buttonClass } from "../components/Button";
import { LegalPage } from "../components/LegalPage";
import { PageHeader } from "../components/PageHeader";
import {
  CANDIDATE_COMPARISON,
  CANDIDATE_PLANS,
  NOT_INCLUDED,
} from "../config/pricing";
import { useAuth } from "../lib/auth";
import { LEGAL_UPDATED } from "../lib/legal";

function Value({ value }: { value: string | boolean }) {
  if (value === true) {
    return <Check size={16} aria-label="incluso" className="mx-auto text-ink" />;
  }
  if (value === false) {
    return <Minus size={16} aria-label="non incluso" className="mx-auto text-ink-soft/70" />;
  }
  return <span className="tabular-nums">{value}</span>;
}

/** Avviso della beta: deve leggersi subito, non essere una riga grigia. */
function BetaNotice() {
  return (
    <div className="flex gap-3 rounded-2xl border-2 border-pop/30 bg-pop-soft px-4 py-4 sm:px-5">
      <span className="mt-0.5 flex size-9 shrink-0 items-center justify-center rounded-full bg-pop text-paper">
        <Info size={17} aria-hidden />
      </span>
      <div className="min-w-0">
        <p className="text-[14px] font-semibold text-ink">Beta gratuita</p>
        <p className="mt-1 text-[13.5px] leading-relaxed text-ink-soft">
          Oggi tutto è incluso nei limiti della beta. I prezzi qui sotto valgono dal lancio e
          possono cambiare.
        </p>
      </div>
    </div>
  );
}

function Plans() {
  return (
    <div className="grid gap-4 sm:grid-cols-3 sm:gap-5">
      {CANDIDATE_PLANS.map((plan) => (
        <article
          key={plan.id}
          className={
            plan.highlighted
              ? "relative flex flex-col rounded-2xl border-2 border-ink bg-ink p-5 pt-6 text-paper shadow-[0_20px_45px_-28px_rgba(15,20,60,0.75)]"
              : "flex flex-col rounded-2xl border border-rule-strong bg-surface p-5"
          }
        >
          {plan.highlighted ? (
            <span className="absolute -top-3 left-5 rounded-full bg-marker px-2.5 py-1 text-[10px] font-bold uppercase tracking-[0.14em] text-ink">
              Consigliato
            </span>
          ) : null}
          <h2
            className={
              plan.highlighted
                ? "!mt-0 !text-[12px] font-semibold uppercase tracking-[0.16em] !text-paper/70"
                : "!mt-0 !text-[12px] font-semibold uppercase tracking-[0.16em] !text-ink-soft"
            }
          >
            {plan.name}
          </h2>
          <p
            className={
              plan.highlighted
                ? "mt-4 font-serif text-[34px] font-semibold leading-none tracking-[-0.03em] text-paper"
                : "mt-4 font-serif text-[34px] font-semibold leading-none tracking-[-0.03em] text-ink"
            }
          >
            {plan.priceLabel}
          </p>
          <p className={plan.highlighted ? "mt-1 text-[12px] text-paper/60" : "mt-1 text-[12px] text-ink-soft"}>
            {plan.period}
          </p>
          <p className="mt-3 text-[11px] font-semibold uppercase tracking-[0.16em] opacity-60">
            Cosa hai
          </p>
          <ul className="mt-2 flex-1 list-none space-y-2 !pl-0 text-[13px] leading-snug">
            {plan.features.map((feature) => (
              <li key={feature} className="flex gap-2">
                <Check
                  size={15}
                  aria-hidden
                  className={
                    plan.highlighted ? "mt-0.5 shrink-0 text-marker" : "mt-0.5 shrink-0 text-ink"
                  }
                />
                <span className={plan.highlighted ? "text-paper/85" : "text-ink-soft"}>
                  {feature}
                </span>
              </li>
            ))}
          </ul>
          {plan.credits === 0 ? (
            <p className="mt-4 rounded-xl border border-alert/30 bg-alert-soft/40 px-3 py-2.5 text-[12px] leading-snug text-ink">
              <strong className="font-semibold">Nessun credito AI gratuito.</strong> Adattamento del
              CV e lettera richiedono un pacchetto. Durante la beta ne hai 3 al mese per provare.
            </p>
          ) : null}
        </article>
      ))}
    </div>
  );
}

function Comparison() {
  return (
    <div className="overflow-x-auto">
      <table className="w-full table-fixed text-[12.5px] sm:text-[13.5px] [&_td]:px-2 [&_th]:px-2">
        <thead>
          <tr>
            <th className="w-[38%]">Voce</th>
            <th className="text-[11px]">
              <span className="block text-center">Gratis</span>
            </th>
            <th className="text-[11px]">
              <span className="block text-center">Pacchetto</span>
            </th>
            <th className="text-[11px]">
              <span className="block text-center">Pass</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {CANDIDATE_COMPARISON.map((row) => (
            <tr key={row.label}>
              <td className="text-ink">{row.label}</td>
              <td className="text-center tabular-nums">
                <Value value={row.free} />
              </td>
              <td className="text-center tabular-nums">
                <Value value={row.pack} />
              </td>
              <td className="text-center tabular-nums">
                <Value value={row.pass} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function NotIncluded() {
  return (
    <ul className="mt-3 grid list-none gap-2 !pl-0 text-[13px] leading-snug">
      {NOT_INCLUDED.map((point) => (
        <li key={point} className="flex gap-2">
          <Minus size={15} aria-hidden className="mt-0.5 shrink-0 text-ink-soft" />
          <span className="text-ink-soft">{point}</span>
        </li>
      ))}
    </ul>
  );
}

/** Prezzi della sezione utenti: solo piani per chi cerca lavoro. */
export default function Prezzi() {
  const { session } = useAuth();

  const content = (
    <>
      <BetaNotice />

      <Plans />

      <p className="text-[12.5px] leading-relaxed text-ink-soft">
        Ricerca, profilo, invio delle candidature e cancellazione dei dati sono gratuiti in tutti i
        piani. Un credito copre un CV adattato o una lettera. I piani a pagamento non sono attivi
        durante la beta, e il piano Gratis non include crediti AI.
      </p>

      <h2 className="!mt-10 text-[20px] font-semibold tracking-[-0.015em] text-ink">Confronto</h2>
      <Comparison />

      <h2 className="!mt-10 text-[20px] font-semibold tracking-[-0.015em] text-ink">
        Cosa non hai in nessun piano
      </h2>
      <NotIncluded />

      {session ? null : (
        <Link to="/iscriviti" className={buttonClass({ className: "inline-flex h-11 px-5" })}>
          Crea l&apos;account
        </Link>
      )}
    </>
  );

  if (!session) {
    return (
      <LegalPage title="Prezzi" updated={LEGAL_UPDATED} showDraftNotice={false}>
        {content}
      </LegalPage>
    );
  }

  return (
    <>
      <PageHeader
        title="Prezzi"
        description="I piani dell'area utenti: ricerca, profilo e invio delle candidature restano gratuiti in tutti i piani."
        actions={
          <Link to="/impostazioni" className={buttonClass({ variant: "secondary" })}>
            Vedi il tuo utilizzo
          </Link>
        }
      />
      <div className="max-w-[1000px] space-y-6">{content}</div>
    </>
  );
}
