import { Link } from "react-router-dom";
import { buttonClass } from "../components/Button";

export default function NonTrovata() {
  return (
    <main className="min-h-dvh bg-paper px-5 py-16 sm:px-8">
      <div className="mx-auto max-w-[560px]">
        <Link
          to="/"
          className="font-sans text-[24px] font-bold tracking-tight text-ink"
        >
          ApplyMe<span className="text-pop">.</span>
        </Link>

        <p className="mt-12 text-[11px] font-semibold uppercase tracking-[0.26em] text-ink-soft">
          Errore 404
        </p>
        <h1 className="mt-3 font-serif text-[34px] leading-tight tracking-[-0.03em] text-ink sm:text-[42px]">
          Questa pagina non esiste.
        </h1>
        <p className="mt-4 text-[15px] leading-relaxed text-ink-soft">
          Il link può essere vecchio o scritto male. Da qui puoi tornare alla home oppure, se hai
          già un account, riprendere dal tuo profilo.
        </p>
        <div className="mt-7 flex flex-wrap gap-3">
          <Link to="/" className={buttonClass()}>
            Torna alla home
          </Link>
          <Link to="/profilo" className={buttonClass({ variant: "secondary" })}>
            Vai al profilo
          </Link>
        </div>

        <nav aria-label="Documenti" className="mt-14 border-t border-rule pt-6">
          <ul className="flex flex-wrap gap-x-6 gap-y-2 text-[13px]">
            <li>
              <Link to="/privacy" className="text-ink-soft underline underline-offset-4">
                Privacy
              </Link>
            </li>
            <li>
              <Link to="/termini" className="text-ink-soft underline underline-offset-4">
                Termini
              </Link>
            </li>
            <li>
              <Link to="/cookie" className="text-ink-soft underline underline-offset-4">
                Cookie
              </Link>
            </li>
          </ul>
        </nav>
      </div>
    </main>
  );
}
