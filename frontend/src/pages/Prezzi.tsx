import { Check, Minus } from "lucide-react";
import { Link } from "react-router-dom";
import { buttonClass } from "../components/Button";
import { LegalPage } from "../components/LegalPage";
import { PageHeader } from "../components/PageHeader";
import {
  ALWAYS_FREE,
  CANDIDATE_COMPARISON,
  CANDIDATE_PLANS,
  ONE_OFF_PASS,
  PRICING_FAQS,
  type CandidateComparisonRow,
} from "../config/pricing";
import { useAuth } from "../lib/auth";
import { LEGAL_UPDATED } from "../lib/legal";

function Value({ value }: { value: string | boolean }) {
  if (value === true) {
    return <Check size={16} aria-label="incluso" className="mx-auto text-ink" />;
  }
  if (value === false) {
    return <Minus size={16} aria-label="non incluso" className="mx-auto text-ink-soft/60" />;
  }
  return <span className="whitespace-nowrap tabular-nums">{value}</span>;
}

function Comparison() {
  const cellsFor = (row: CandidateComparisonRow) => [row.free, row.plus, row.premium, row.pass];

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[560px] text-[13px]">
        <thead>
          <tr>
            <th className="w-[38%] pb-3 text-left text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-soft">
              Cosa include
            </th>
            {CANDIDATE_PLANS.map((plan) => (
              <th
                key={plan.id}
                className="pb-3 text-center text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-soft"
              >
                {plan.name}
              </th>
            ))}
            <th className="pb-3 text-center text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-soft">
              Pass 30 gg
            </th>
          </tr>
        </thead>
        <tbody>
          {CANDIDATE_COMPARISON.map((row) => (
            <tr key={row.label}>
              <td className="border-t border-rule py-2.5 pr-4 text-ink-soft">{row.label}</td>
              {cellsFor(row).map((value, index) => (
                <td
                  key={`${row.label}-${index}`}
                  className="border-t border-rule px-2 py-2.5 text-center text-ink"
                >
                  <Value value={value} />
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Plans() {
  return (
    <div className="grid gap-3 sm:grid-cols-3 sm:gap-4">
      {CANDIDATE_PLANS.map((plan) => (
        <article
          key={plan.id}
          className={
            plan.highlighted
              ? "flex flex-col rounded-2xl border border-ink bg-ink p-5 text-paper"
              : "flex flex-col rounded-2xl border border-rule bg-surface p-5"
          }
        >
          <div className="flex min-h-[20px] items-center justify-between gap-2">
            <h2
              className={
                plan.highlighted
                  ? "!mt-0 !text-[12px] font-semibold uppercase tracking-[0.16em] !text-paper/70"
                  : "!mt-0 !text-[12px] font-semibold uppercase tracking-[0.16em] !text-ink-soft"
              }
            >
              {plan.name}
            </h2>
            {plan.highlighted ? (
              <span className="rounded-full bg-marker px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-[0.1em] text-ink">
                Consigliato
              </span>
            ) : null}
          </div>

          <p className="mt-4 text-[32px] font-semibold leading-none tracking-[-0.03em] tabular-nums">
            {plan.priceLabel}
          </p>
          <p
            className={
              plan.highlighted
                ? "mt-2 text-[12px] text-paper/60"
                : "mt-2 text-[12px] text-ink-soft"
            }
          >
            {plan.period}
          </p>
          <p
            className={
              plan.highlighted
                ? "mt-4 text-[13px] leading-relaxed text-paper/75"
                : "mt-4 text-[13px] leading-relaxed text-ink-soft"
            }
          >
            {plan.tagline}
          </p>

          <ul className="mt-5 flex-1 list-none space-y-2.5 !pl-0 text-[13px] leading-snug">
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
  );
}

function Pass() {
  return (
    <section className="rounded-2xl border border-pop/25 bg-pop-soft/60 p-5 sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-3">
        <div className="min-w-0">
          <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-ink-soft">
            Una tantum · nessun rinnovo
          </p>
          <h2 className="!mt-2 !text-[20px] font-semibold tracking-[-0.015em] text-ink">
            {ONE_OFF_PASS.name}
          </h2>
        </div>
        <div className="text-right">
          <p className="text-[28px] font-semibold leading-none tracking-[-0.03em] tabular-nums text-ink">
            {ONE_OFF_PASS.priceLabel}
          </p>
          <p className="mt-1.5 text-[12px] text-ink-soft">{ONE_OFF_PASS.period}</p>
        </div>
      </div>
      <p className="mt-3 max-w-[62ch] text-[13.5px] leading-relaxed text-ink-soft">
        {ONE_OFF_PASS.description}
      </p>
      <ul className="mt-4 grid list-none gap-2 !pl-0 text-[13px] leading-snug sm:grid-cols-2">
        {ONE_OFF_PASS.features.map((feature) => (
          <li key={feature} className="flex gap-2">
            <Check size={15} aria-hidden className="mt-0.5 shrink-0 text-ink" />
            <span className="text-ink-soft">{feature}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

function AlwaysFree() {
  return (
    <section className="rounded-2xl border border-rule bg-surface p-5 sm:p-6">
      <h2 className="!mt-0 !text-[16px] font-semibold text-ink">Sempre gratis, in ogni piano</h2>
      <ul className="mt-3 grid list-none gap-2 !pl-0 text-[13px] leading-snug sm:grid-cols-2">
        {ALWAYS_FREE.map((item) => (
          <li key={item} className="flex gap-2">
            <Check size={15} aria-hidden className="mt-0.5 shrink-0 text-ink" />
            <span className="text-ink-soft">{item}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

export default function Prezzi() {
  const { session } = useAuth();

  const content = (
    <div className="space-y-10">
      <div>
        <Plans />
        <p className="mt-4 text-[12.5px] leading-relaxed text-ink-soft">
          Prezzi di lancio, IVA inclusa. I piani a pagamento non hanno ancora un pulsante di
          acquisto: si attivano con il lancio, mentre il piano Free è già utilizzabile.
        </p>
      </div>

      <Pass />

      <AlwaysFree />

      <section aria-labelledby="confronto">
        <h2
          id="confronto"
          className="!mt-0 !text-[20px] font-semibold tracking-[-0.015em] text-ink"
        >
          Confronto
        </h2>
        <p className="mt-2 mb-4 max-w-[62ch] text-[13px] leading-relaxed text-ink-soft">
          Ricerca e invio non hanno un tetto mensile di piano: valgono i limiti giornalieri
          anti-abuso, uguali per tutti. I crediti AI sono mensili e si azzerano il primo del mese.
        </p>
        <Comparison />
      </section>

      <section aria-labelledby="domande">
        <h2 id="domande" className="!mt-0 !text-[20px] font-semibold tracking-[-0.015em] text-ink">
          Domande frequenti
        </h2>
        <div className="mt-3">
          {PRICING_FAQS.map((faq) => (
            <div key={faq.q} className="border-t border-rule py-4">
              <h3 className="!mt-0 !text-[14.5px] font-semibold text-ink">{faq.q}</h3>
              <p className="mt-1.5 max-w-[68ch] text-[13.5px] leading-relaxed text-ink-soft">
                {faq.a}
              </p>
            </div>
          ))}
        </div>
      </section>

      {session ? null : (
        <div className="flex flex-wrap items-center gap-3">
          <Link to="/iscriviti" className={buttonClass({ className: "h-11 px-5" })}>
            Crea l&apos;account gratis
          </Link>
          <span className="text-[12.5px] text-ink-soft">Nessuna carta richiesta.</span>
        </div>
      )}
    </div>
  );

  if (!session) {
    return (
      <LegalPage
        title="Prezzi"
        updated={LEGAL_UPDATED}
        showDraftNotice={false}
        intro={
          <>
            Un piano Free per creare il profilo e provare il matching, due piani mensili per chi
            cerca ogni giorno e un pass da 30 giorni per chi non vuole un abbonamento.
          </>
        }
      >
        {content}
      </LegalPage>
    );
  }

  return (
    <>
      <PageHeader
        title="Prezzi"
        description="Il tuo piano, i limiti mensili e il pass da 30 giorni. Il piano Free resta attivo senza carta."
        actions={
          <Link to="/impostazioni" className={buttonClass({ variant: "secondary" })}>
            Vedi il tuo utilizzo
          </Link>
        }
      />
      <div className="max-w-[1000px]">{content}</div>
    </>
  );
}
