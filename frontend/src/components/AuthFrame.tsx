import type { ReactNode } from "react";
import { Link } from "react-router-dom";

const legalLinks = [
  { to: "/privacy", label: "Privacy" },
  { to: "/termini", label: "Termini" },
  { to: "/cookie", label: "Cookie" },
];

export function AuthFrame({
  eyebrow,
  title,
  description,
  children,
  footer,
}: {
  eyebrow: string;
  title: string;
  description: string;
  children: ReactNode;
  footer?: ReactNode;
}) {
  return (
    <main className="min-h-dvh bg-paper px-5 py-10 sm:px-8 sm:py-14">
      <div className="mx-auto flex min-h-[calc(100dvh-5rem)] w-full max-w-[480px] flex-col justify-center">
        <Link to="/" className="inline-flex w-fit items-baseline gap-1 font-sans text-[24px] font-bold tracking-tight">
          ApplyMe<span className="text-marker">.</span>
        </Link>

        <div className="mt-9">
          <p className="text-[11px] font-semibold uppercase tracking-[0.2em] text-ink-soft">
            {eyebrow}
          </p>
          <h1 className="mt-3 font-serif text-[34px] leading-[1.05] tracking-[-0.035em] sm:text-[40px]">
            {title}
          </h1>
          <p className="mt-4 max-w-[45ch] text-[15px] leading-[1.65] text-ink-soft">
            {description}
          </p>
        </div>

        <div className="mt-8 rounded-2xl border border-rule bg-surface p-5 shadow-[0_18px_50px_-42px_rgba(0,0,0,0.45)] sm:p-7">
          {children}
        </div>

        {footer ? <div className="mt-6 text-[13px] text-ink-soft">{footer}</div> : null}

        <nav aria-label="Documenti legali" className="mt-8 border-t border-rule pt-4">
          <ul className="flex flex-wrap gap-x-5 gap-y-2 text-[12px]">
            {legalLinks.map((link) => (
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
          <p className="mt-2 text-[11px] leading-relaxed text-ink-soft">
            Il testo del CV è elaborato da un provider AI esterno. Dettagli in{" "}
            <Link to="/privacy" className="underline underline-offset-4 hover:text-ink">
              Privacy
            </Link>
            .
          </p>
        </nav>
      </div>
    </main>
  );
}
