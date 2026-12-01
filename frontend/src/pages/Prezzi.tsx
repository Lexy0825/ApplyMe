import { Check, Minus } from "lucide-react";
import { Link } from "react-router-dom";
import { Badge } from "../components/Badge";
import { buttonClass } from "../components/Button";
import { LegalPage } from "../components/LegalPage";
import {
  BETA_BANNER,
  CANDIDATE_COMPARISON,
  CANDIDATE_PLANS,
  NOT_INCLUDED,
} from "../config/pricing";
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

/** Prezzi della sezione utenti: solo piani per chi cerca lavoro. */
export default function Prezzi() {
  return (
    <LegalPage
      title="Prezzi"
      updated={LEGAL_UPDATED}
      intro={<>{BETA_BANNER}</>}
      showDraftNotice={false}
    >
      <div className="grid gap-4 sm:grid-cols-3">
        {CANDIDATE_PLANS.map((plan) => (
          <article
            key={plan.id}
            className={
              plan.highlighted
                ? "flex flex-col rounded-2xl border-2 border-ink bg-ink p-5 text-paper"
                : "flex flex-col rounded-2xl border border-rule-strong bg-surface p-5"
            }
          >
            <div className="flex min-h-[22px] items-center justify-between gap-2">
              <h2
                className={
                  plan.highlighted
                    ? "!mt-0 !text-[12px] font-semibold uppercase tracking-[0.16em] !text-paper/70"
                    : "!mt-0 !text-[12px] font-semibold uppercase tracking-[0.16em] !text-ink-soft"
                }
              >
                {plan.name}
              </h2>
              {plan.highlighted ? <Badge tone="marker">consigliato</Badge> : null}
            </div>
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
          </article>
        ))}
      </div>

      <p className="text-[12.5px] leading-relaxed text-ink-soft">
        Ricerca, profilo, invio delle candidature e cancellazione dei dati sono gratuiti in tutti i
        piani. Un credito copre un CV adattato o una lettera. I piani a pagamento non sono attivi
        durante la beta.
      </p>

      <h2>Confronto</h2>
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

      <h2>Cosa non hai in nessun piano</h2>
      <ul className="mt-3 grid list-none gap-2 !pl-0 text-[13px] leading-snug">
        {NOT_INCLUDED.map((point) => (
          <li key={point} className="flex gap-2">
            <Minus size={15} aria-hidden className="mt-0.5 shrink-0 text-ink-soft" />
            <span className="text-ink-soft">{point}</span>
          </li>
        ))}
      </ul>

      <Link to="/iscriviti" className={buttonClass({ className: "mt-1 inline-flex h-11 px-5" })}>
        Crea l&apos;account
      </Link>
    </LegalPage>
  );
}
