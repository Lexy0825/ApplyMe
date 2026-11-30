import { Check, Clock } from "lucide-react";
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
  CANDIDATE_PLANS,
  COACHING_OFFERS,
  CREDIT_TOOLS,
  PRICING_FAQS,
} from "../config/pricing";
import { LEGAL_UPDATED } from "../lib/legal";

export default function Prezzi() {
  return (
    <LegalPage
      title="Prezzi"
      updated={LEGAL_UPDATED}
      intro={<>{BETA_BANNER}</>}
    >
      <section
        aria-labelledby="sempre-gratis"
        className="rounded-2xl border border-rule bg-surface p-5"
      >
        <h2 id="sempre-gratis" className="!mt-0 !text-[16px] !font-semibold">
          Sempre gratis
        </h2>
        <p className="mt-1 text-[13px] leading-relaxed text-ink-soft">
          Queste funzioni non consumano crediti e non dipendono dal piano.
        </p>
        <ul className="mt-3 grid gap-2 text-[13px] leading-snug sm:grid-cols-2">
          {ALWAYS_FREE.map((point) => (
            <li key={point} className="flex gap-2">
              <Check size={15} aria-hidden className="mt-0.5 shrink-0 text-marker" />
              <span>{point}</span>
            </li>
          ))}
        </ul>
        <p className="mt-3 text-[12.5px] leading-relaxed text-ink-soft">{ANTI_ABUSE_NOTE}</p>
      </section>

      <h2>Cosa usa i crediti AI</h2>
      <p>
        Un credito è un&apos;operazione AI. Il pool è mensile e condiviso: adattamento del CV
        e lettera scalano dallo stesso totale.
      </p>
      <div className="overflow-x-auto">
        <table className="min-w-[460px]">
          <thead>
            <tr>
              <th>Strumento</th>
              <th>Crediti</th>
              <th>Cosa ottieni</th>
            </tr>
          </thead>
          <tbody>
            {CREDIT_TOOLS.map((item) => (
              <tr key={item.tool}>
                <td className="text-ink">{item.tool}</td>
                <td className="tabular-nums">{item.credits}</td>
                <td>{item.outcome}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <h2>Listino indicativo</h2>
      <p>
        Prezzi al lancio, non ancora in vendita: durante la beta non c&apos;è nulla da
        acquistare e nessuna carta da inserire.
      </p>
      <div className="grid gap-4 sm:grid-cols-3">
        {CANDIDATE_PLANS.map((plan) => (
          <article
            key={plan.id}
            className={
              plan.highlighted
                ? "flex flex-col rounded-2xl border-2 border-ink bg-ink p-5 text-paper"
                : "flex flex-col rounded-2xl border border-rule bg-paper p-5"
            }
          >
            <div className="flex items-center justify-between gap-2">
              <h3
                className={
                  plan.highlighted
                    ? "!mt-0 !text-[13px] !font-semibold uppercase !tracking-[0.16em] !text-paper/70"
                    : "!mt-0 !text-[13px] !font-semibold uppercase !tracking-[0.16em] !text-ink-soft"
                }
              >
                {plan.name}
              </h3>
              {plan.highlighted ? <Badge tone="marker">consigliato</Badge> : null}
            </div>
            <p
              className={
                plan.highlighted
                  ? "mt-4 font-serif text-[32px] font-semibold leading-none tracking-[-0.03em]"
                  : "mt-4 font-serif text-[32px] font-semibold leading-none tracking-[-0.03em] text-ink"
              }
            >
              {plan.priceLabel}
            </p>
            <p
              className={
                plan.highlighted
                  ? "mt-1 text-[12px] text-paper/60"
                  : "mt-1 text-[12px] text-ink-soft"
              }
            >
              {plan.period} · {plan.credits} crediti AI
            </p>
            <p
              className={
                plan.highlighted
                  ? "mt-3 text-[13px] leading-snug text-paper/85"
                  : "mt-3 text-[13px] leading-snug text-ink-soft"
              }
            >
              {plan.tagline}
            </p>
            <ul className="mt-4 flex-1 space-y-2 text-[13px] leading-snug">
              {plan.features.map((feature) => (
                <li key={feature} className="flex gap-2">
                  <Check
                    size={15}
                    aria-hidden
                    className={
                      plan.highlighted
                        ? "mt-0.5 shrink-0 text-marker"
                        : "mt-0.5 shrink-0 text-ink-soft"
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
        I piani a pagamento non sono attivi: i pulsanti di acquisto arriveranno solo dopo
        la pubblicazione di condizioni e prezzi definitivi.
      </p>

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
        Colloquio simulato in testo, coach stipendio e analisi del portfolio non sono
        ancora disponibili: non hanno una data, non si possono attivare e non consumano
        crediti finché non arrivano.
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
        Le licenze per università, ITS, scuole, career service, associazioni e agenzie
        autorizzate sono descritte nella <Link to="/business">pagina per enti e scuole</Link>.
        ApplyMe non fornisce candidati né shortlist alle aziende.
      </p>

      <h2>Iscriviti</h2>
      <p>
        La beta è gratuita. Creando l&apos;account hai 3 crediti AI al mese e tutte le
        funzioni sempre gratuite.
      </p>
      <Link to="/iscriviti" className={buttonClass({ className: "mt-2 inline-flex h-11 px-5" })}>
        Registrati
      </Link>

      <WaitlistForm />
    </LegalPage>
  );
}
