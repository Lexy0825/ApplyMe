import { Check, Clock, Minus } from "lucide-react";
import { Link } from "react-router-dom";
import { Badge } from "../components/Badge";
import { buttonClass } from "../components/Button";
import { ComingSoonTools } from "../components/ComingSoon";
import { LegalPage } from "../components/LegalPage";
import { WaitlistForm } from "../components/WaitlistForm";
import {
  ALWAYS_FREE,
  ANTI_ABUSE_NOTE,
  BETA_BANNER,
  CANDIDATE_COMPARISON,
  CANDIDATE_PLANS,
  COACHING_OFFERS,
  CREDIT_TOOLS,
  NOT_INCLUDED,
  PRICING_FAQS,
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

export default function Prezzi() {
  return (
    <LegalPage title="Prezzi" updated={LEGAL_UPDATED} intro={<>{BETA_BANNER}</>}>
      <section
        aria-labelledby="sempre-gratis"
        className="rounded-2xl border border-rule bg-surface p-5"
      >
        <h2 id="sempre-gratis" className="!mt-0 !text-[16px] !font-semibold">
          Sempre gratis, senza crediti
        </h2>
        <p className="mt-1 text-[13px] leading-relaxed text-ink-soft">
          Queste funzioni non consumano crediti e restano uguali in tutti i piani.
        </p>
        <ul className="mt-3 grid gap-2 text-[13px] leading-snug sm:grid-cols-2">
          {ALWAYS_FREE.map((point) => (
            <li key={point} className="flex gap-2">
              <Check size={15} aria-hidden className="mt-0.5 shrink-0 text-ink" />
              <span>{point}</span>
            </li>
          ))}
        </ul>
        <p className="mt-3 text-[12.5px] leading-relaxed text-ink-soft">{ANTI_ABUSE_NOTE}</p>
      </section>

      <h2>Cosa paghi, se paghi</h2>
      <p>
        Solo due operazioni consumano un credito: adattare il CV a un annuncio e scrivere la
        lettera. Il credito si scala quando l&apos;operazione parte; se fallisce, torna
        disponibile.
      </p>
      <div className="mt-5 grid gap-4 sm:grid-cols-3">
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
              <h3
                className={
                  plan.highlighted
                    ? "!mt-0 text-[12px] font-semibold uppercase tracking-[0.16em] !text-paper/70"
                    : "!mt-0 text-[12px] font-semibold uppercase tracking-[0.16em] !text-ink-soft"
                }
              >
                {plan.name}
              </h3>
              {plan.highlighted ? <Badge tone="marker">consigliato</Badge> : null}
            </div>
            <p
              className={
                plan.highlighted
                  ? "mt-4 font-serif text-[34px] font-semibold leading-none tracking-[-0.03em]"
                  : "mt-4 font-serif text-[34px] font-semibold leading-none tracking-[-0.03em] text-ink"
              }
            >
              {plan.priceLabel}
            </p>
            <p
              className={
                plan.highlighted ? "mt-1 text-[12px] text-paper/60" : "mt-1 text-[12px] text-ink-soft"
              }
            >
              {plan.period}
            </p>
            <p
              className={
                plan.highlighted
                  ? "mt-1 text-[13px] font-semibold text-paper"
                  : "mt-1 text-[13px] font-semibold text-ink"
              }
            >
              {plan.credits} crediti AI
            </p>
            <p
              className={
                plan.highlighted
                  ? "mt-3 text-[13px] leading-snug text-paper/80"
                  : "mt-3 text-[13px] leading-snug text-ink-soft"
              }
            >
              {plan.tagline}
            </p>
            <ul className="mt-4 flex-1 list-none space-y-2 !pl-0 text-[13px] leading-snug">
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
        I piani a pagamento non sono ancora attivi: durante la beta non c&apos;è nulla da
        acquistare e nessuna carta da inserire.
      </p>

      <h2>Le differenze in una tabella</h2>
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

      <h2>Cosa non compri con nessun piano</h2>
      <ul className="mt-3 grid list-none gap-2 !pl-0 text-[13px] leading-snug">
        {NOT_INCLUDED.map((point) => (
          <li key={point} className="flex gap-2">
            <Minus size={15} aria-hidden className="mt-0.5 shrink-0 text-ink-soft" />
            <span className="text-ink-soft">{point}</span>
          </li>
        ))}
      </ul>

      <h2>A cosa serve un credito</h2>
      <div className="overflow-x-auto">
        <table className="w-full table-fixed text-[12.5px] sm:text-[13.5px] [&_td]:px-2 [&_th]:px-2">
          <thead>
            <tr>
              <th className="w-[32%]">Strumento</th>
              <th className="w-[18%]">
                <span className="block text-center">Crediti</span>
              </th>
              <th>Cosa ottieni</th>
            </tr>
          </thead>
          <tbody>
            {CREDIT_TOOLS.map((item) => (
              <tr key={item.tool}>
                <td className="text-ink">{item.tool}</td>
                <td className="text-center tabular-nums">{item.credits}</td>
                <td>{item.outcome}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <h2>Coaching a consumo</h2>
      <div className="grid gap-3 sm:grid-cols-2">
        {COACHING_OFFERS.map((offer) => (
          <article
            key={offer.id}
            className="rounded-2xl border border-dashed border-rule-strong bg-surface p-4"
          >
            <div className="flex items-center justify-between gap-2">
              <h3 className="!mt-0 !text-[14px] !font-semibold">{offer.name}</h3>
              <Badge tone="neutral">in arrivo</Badge>
            </div>
            <p className="mt-2 flex items-center gap-2 text-[13px] text-ink-soft">
              <Clock size={15} aria-hidden />
              {offer.priceLabel} · {offer.status}
            </p>
            <p className="mt-2 text-[12.5px] leading-relaxed text-ink-soft">
              {offer.description} Non è ancora acquistabile e non consuma crediti.
            </p>
          </article>
        ))}
      </div>

      <h2>In arrivo</h2>
      <p>
        Colloquio simulato in testo, coach stipendio e analisi del portfolio non sono ancora
        disponibili: non hanno una data e non consumano crediti finché non arrivano.
      </p>
      <ComingSoonTools className="mt-3" />

      <h2>Domande frequenti</h2>
      {PRICING_FAQS.map((faq) => (
        <div key={faq.q}>
          <h3>{faq.q}</h3>
          <p>{faq.a}</p>
        </div>
      ))}

      <h2>Enti e scuole</h2>
      <p>
        Le licenze per università, ITS, scuole, career service, associazioni e agenzie autorizzate
        sono descritte nella <Link to="/business">pagina per enti e scuole</Link>. ApplyMe non
        fornisce candidati né shortlist alle aziende.
      </p>

      <h2>Iscriviti</h2>
      <p>
        La beta è gratuita. Creando l&apos;account hai 3 crediti AI al mese e tutte le funzioni
        sempre gratuite.
      </p>
      <Link to="/iscriviti" className={buttonClass({ className: "mt-2 inline-flex h-11 px-5" })}>
        Registrati
      </Link>

      <WaitlistForm />
    </LegalPage>
  );
}
