import type { ReactNode } from "react";
import { Link } from "react-router-dom";

const links = [
  { to: "/prezzi", label: "Prezzi" },
  { to: "/business", label: "Enti e scuole" },
  { to: "/privacy", label: "Privacy" },
  { to: "/cookie", label: "Cookie" },
  { to: "/termini", label: "Termini" },
  { to: "/ai-act", label: "Trasparenza AI" },
];

interface LegalPageProps {
  title: string;
  updated: string;
  intro?: ReactNode;
  /** I documenti legali mostrano l'avviso di bozza; la pagina prezzi no. */
  showDraftNotice?: boolean;
  children: ReactNode;
}

/**
 * Impaginazione condivisa dei documenti legali e della pagina prezzi.
 * Stesso canvas del resto dell'app, larghezza di lettura stretta.
 */
export function LegalPage({
  title,
  updated,
  intro,
  showDraftNotice = true,
  children,
}: LegalPageProps) {
  return (
    <main className="min-h-dvh bg-paper">
      <div className="mx-auto w-full max-w-[860px] px-5 pb-20 pt-12 sm:px-8">
        <Link
          to="/"
          className="inline-flex items-center gap-2 text-[11px] font-semibold uppercase tracking-[0.26em] text-ink-soft transition-colors hover:text-ink"
        >
          ← ApplyMe
        </Link>

        <h1 className="mt-7 text-[clamp(30px,4.4vw,46px)] leading-[1.04] tracking-[-0.035em] text-ink">
          {title}
        </h1>
        <p className="mt-3 text-[13px] text-ink-soft">Ultimo aggiornamento: {updated}</p>

        {intro ? (
          <div className="mt-6 border-l-2 border-pop pl-4 text-[15px] leading-[1.7] text-ink-soft">
            {intro}
          </div>
        ) : null}

        {showDraftNotice ? (
          <p className="mt-6 rounded-xl border border-alert/35 bg-alert-soft/50 px-4 py-3 text-[12.5px] leading-relaxed text-ink">
            <strong className="font-semibold">Bozza da validare.</strong> Questo documento
            descrive il funzionamento reale del prodotto, ma i campi tra parentesi quadre
            (ragione sociale, indirizzo, P.IVA, contatti, fornitori) vanno completati e il
            testo va rivisto da un legale prima della pubblicazione in produzione.
          </p>
        ) : null}

        <article
          className="mt-10 space-y-7 text-[15px] leading-[1.72] text-ink-soft [&_a]:text-ink [&_a]:underline [&_a]:underline-offset-4 [&_h2]:mt-10 [&_h2]:text-[20px] [&_h2]:font-semibold [&_h2]:tracking-[-0.015em] [&_h2]:text-ink [&_h3]:mt-6 [&_h3]:text-[15px] [&_h3]:font-semibold [&_h3]:text-ink [&_li]:pl-0.5 [&_ol]:list-decimal [&_ol]:space-y-2 [&_ol]:pl-5 [&_strong]:font-semibold [&_strong]:text-ink [&_table]:w-full [&_table]:border-collapse [&_table]:text-[13.5px] [&_td]:border-t [&_td]:border-rule [&_td]:px-3 [&_td]:py-2.5 [&_td]:align-top [&_th]:border-b [&_th]:border-rule-strong [&_th]:px-3 [&_th]:py-2 [&_th]:text-left [&_th]:font-semibold [&_th]:text-ink [&_ul]:list-disc [&_ul]:space-y-2 [&_ul]:pl-5"
        >
          {children}
        </article>

        <nav aria-label="Documenti" className="mt-14 border-t border-rule pt-6">
          <ul className="flex flex-wrap gap-x-6 gap-y-2 text-[13px]">
            {links.map((link) => (
              <li key={link.to}>
                <Link
                  to={link.to}
                  className="text-ink-soft underline underline-offset-4 transition-colors hover:text-ink"
                >
                  {link.label}
                </Link>
              </li>
            ))}
          </ul>
          <p className="mt-5 text-[12px] leading-relaxed text-ink-soft">
            ApplyMe — [DA COMPILARE: ragione sociale], [DA COMPILARE: indirizzo], P.IVA{" "}
            [DA COMPILARE]. Contatti: [DA COMPILARE: email di contatto].
          </p>
        </nav>
      </div>
    </main>
  );
}
