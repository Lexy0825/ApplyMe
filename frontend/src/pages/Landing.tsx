import { Link } from "react-router-dom";
import { buttonClass } from "../components/Button";

export default function Landing() {
  return (
    <main className="relative flex min-h-dvh flex-col items-center justify-center overflow-hidden bg-paper px-5 py-16 text-center sm:px-8">
      <p className="text-[12px] font-semibold uppercase tracking-[0.24em] text-ink-soft">
        ApplyMe<span className="text-pop">.</span>
      </p>

      <h1 className="mt-7 max-w-[13ch] text-[clamp(52px,10vw,132px)] font-bold leading-[0.88] tracking-[-0.06em] text-ink">
        Il lavoro giusto,
        <span className="mt-2 block">
          <span className="mark">senza rumore.</span>
        </span>
      </h1>

      <p className="mt-8 max-w-[48ch] text-[16px] leading-relaxed text-ink-soft sm:text-[18px]">
        ApplyMe legge il tuo CV, trova gli annunci che ti somigliano e prepara ogni candidatura
        con te.
      </p>

      <div className="mt-10 flex flex-wrap items-center justify-center gap-3">
        <Link to="/iscriviti" className={buttonClass({ className: "h-12 px-6 text-[15px]" })}>
          Crea il tuo account
        </Link>
        <Link
          to="/accedi"
          className={buttonClass({ variant: "secondary", className: "h-12 px-6 text-[15px]" })}
        >
          Accedi
        </Link>
      </div>

      <p className="mt-16 text-[12px] tracking-[0.02em] text-ink-soft">
        CV su misura · ricerca · candidature
      </p>
    </main>
  );
}
