import { Link } from "react-router-dom";
import { Badge } from "../components/Badge";
import { buttonClass } from "../components/Button";
import { PaletteMenu } from "../components/PalettePicker";

const steps = [
  {
    title: "Carica il CV",
    body: "Un PDF. Estraiamo esperienze, competenze e formazione, con la provenienza di ogni dato.",
  },
  {
    title: "Controlla il profilo",
    body: "Ogni informazione ha una fonte e una confidenza. Correggi ciò che il modello ha letto male.",
  },
  {
    title: "Scegli gli annunci",
    body: "Il punteggio di affinità è deterministico e spiegato: sai perché un annuncio è più adatto.",
  },
  {
    title: "Approva CV e lettera",
    body: "Vedi le modifiche una per una, accetti solo quelle vere, generi i PDF e decidi tu se inviare.",
  },
];

const legalLinks = [
  { to: "/prezzi", label: "Prezzi" },
  { to: "/business", label: "Enti e scuole" },
  { to: "/privacy", label: "Privacy" },
  { to: "/termini", label: "Termini" },
  { to: "/cookie", label: "Cookie" },
];

export default function Landing() {
  return (
    <main className="min-h-dvh bg-paper">
      <header className="mx-auto flex w-full max-w-[1080px] items-center justify-between gap-4 px-5 py-6 sm:px-8">
        <div className="flex items-center gap-3">
          <Link to="/" className="font-sans text-[24px] font-bold tracking-tight text-ink">
            ApplyMe<span className="text-pop">.</span>
          </Link>
          <Badge tone="marker" title="Il prodotto è in beta: funzioni e testi possono cambiare">
            Beta
          </Badge>
        </div>
        <div className="flex items-center gap-2">
          <Link
            to="/prezzi"
            className="hidden text-[13px] font-medium text-ink-soft underline-offset-4 hover:text-ink hover:underline sm:inline"
          >
            Prezzi
          </Link>
          <Link
            to="/accedi"
            className={buttonClass({ variant: "ghost", size: "sm" })}
          >
            Accedi
          </Link>
          <PaletteMenu />
        </div>
      </header>

      <section
        data-tour="landing-hero"
        className="mx-auto w-full max-w-[1080px] px-5 pb-14 pt-8 sm:px-8 sm:pt-14"
      >
        <p className="text-[11px] font-semibold uppercase tracking-[0.28em] text-ink-soft">
          Candidature, non scommesse
        </p>
        <h1 className="mt-5 max-w-[20ch] font-serif text-[clamp(36px,6vw,62px)] leading-[1.02] tracking-[-0.04em] text-ink">
          Prepara candidature su misura, decidi tu cosa inviare.
        </h1>
        <p className="mt-6 max-w-[58ch] text-[16px] leading-[1.7] text-ink-soft sm:text-[17px]">
          ApplyMe legge il tuo CV, cerca annunci compatibili, spiega il punteggio e prepara CV e
          lettera per una posizione. Non si candida al posto tuo: nessuna email parte senza il tuo
          comando.
        </p>
        <div className="mt-8 flex flex-wrap items-center gap-3">
          <Link to="/iscriviti" className={buttonClass({ className: "h-12 px-6 text-[15px]" })}>
            Crea il tuo account
          </Link>
          <Link
            to="/accedi"
            className={buttonClass({
              variant: "secondary",
              className: "h-12 px-6 text-[15px]",
            })}
          >
            Ho già un account
          </Link>
        </div>
        <p className="mt-4 text-[12px] text-ink-soft">
          Gratis per iniziare. Serve un&apos;email valida e un CV in PDF.
        </p>
      </section>

      <section
        aria-labelledby="come-funziona"
        data-tour="landing-passi"
        className="border-y border-rule bg-surface"
      >
        <div className="mx-auto w-full max-w-[1080px] px-5 py-14 sm:px-8">
          <h2 id="come-funziona" className="text-[clamp(24px,3vw,32px)] tracking-[-0.02em]">
            Come funziona
          </h2>
          <p className="mt-3 max-w-[58ch] text-[15px] leading-relaxed text-ink-soft">
            Quattro passi, tutti sotto il tuo controllo. Puoi fermarti a ogni passaggio.
          </p>
          <ol className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {steps.map((step, index) => (
              <li key={step.title} className="border-t-2 border-ink pt-4">
                <span className="font-sans text-[12px] font-semibold tabular-nums text-ink-soft">
                  0{index + 1}
                </span>
                <h3 className="mt-1 text-[17px] font-semibold tracking-[-0.01em] text-ink">
                  {step.title}
                </h3>
                <p className="mt-2 text-[13.5px] leading-relaxed text-ink-soft">{step.body}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section
        aria-labelledby="i-tuoi-dati"
        data-tour="landing-dati"
        className="mx-auto w-full max-w-[1080px] px-5 py-14 sm:px-8"
      >
        <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)] lg:gap-14">
          <div>
            <h2 id="i-tuoi-dati" className="text-[clamp(24px,3vw,32px)] tracking-[-0.02em]">
              I tuoi dati
            </h2>
            <p className="mt-3 max-w-[46ch] text-[15px] leading-relaxed text-ink-soft">
              Il CV è un documento personale. Qui non diventa un prodotto per qualcun altro.
            </p>
          </div>
          <ul className="space-y-5">
            <li className="border-l-2 border-marker pl-4">
              <p className="text-[15px] font-semibold text-ink">Puoi cancellare tutto, davvero</p>
              <p className="mt-1 text-[14px] leading-relaxed text-ink-soft">
                Dalle impostazioni esporti i tuoi dati in JSON oppure elimini account, CV, lettere
                e candidature. La cancellazione è immediata e non richiede di scrivere
                all&apos;assistenza.
              </p>
            </li>
            <li className="border-l-2 border-marker pl-4">
              <p className="text-[15px] font-semibold text-ink">Nessun invio automatico</p>
              <p className="mt-1 text-[14px] leading-relaxed text-ink-soft">
                Ogni candidatura richiede CV approvato, lettera approvata e un tuo clic esplicito.
                Non esiste una modalità &quot;candidati a tutto&quot;.
              </p>
            </li>
            <li className="border-l-2 border-marker pl-4">
              <p className="text-[15px] font-semibold text-ink">Nessuno scraping aggressivo</p>
              <p className="mt-1 text-[14px] leading-relaxed text-ink-soft">
                Leggiamo solo fonti pubbliche che lo consentono, con link all&apos;annuncio
                originale. Niente login automatici, CAPTCHA aggirati o rotazione di proxy.
              </p>
            </li>
            <li className="border-l-2 border-marker pl-4">
              <p className="text-[15px] font-semibold text-ink">
                L&apos;AI propone, tu approvi
              </p>
              <p className="mt-1 text-[14px] leading-relaxed text-ink-soft">
                Il testo del CV viene inviato a un provider di modelli linguistici esterno per
                estrarre il profilo e preparare adattamento e lettera. Ogni modifica resta una
                proposta finché non la approvi.
              </p>
            </li>
          </ul>
        </div>
      </section>

      <section className="border-t border-rule bg-ink text-paper">
        <div className="mx-auto flex w-full max-w-[1080px] flex-wrap items-center justify-between gap-6 px-5 py-12 sm:px-8">
          <div>
            <h2 className="text-[clamp(22px,2.6vw,28px)] tracking-[-0.02em]">
              Inizia dal tuo CV.
            </h2>
            <p className="mt-2 max-w-[46ch] text-[14px] leading-relaxed text-paper/65">
              Serve un PDF e pochi minuti. Puoi cancellare l&apos;account quando vuoi.
            </p>
          </div>
          <Link
            to="/iscriviti"
            className={buttonClass({ variant: "inverse", className: "h-12 px-6 text-[15px]" })}
          >
            Crea il tuo account
          </Link>
        </div>
      </section>

      <footer className="mx-auto w-full max-w-[1080px] px-5 py-10 sm:px-8">
        <div className="flex flex-wrap items-start justify-between gap-6">
          <div>
            <p className="font-sans text-[18px] font-bold tracking-tight text-ink">
              ApplyMe<span className="text-pop">.</span>
            </p>
            <p className="mt-2 max-w-[42ch] text-[12px] leading-relaxed text-ink-soft">
              Strumento di preparazione alle candidature. Non è un servizio di recruiting e non
              garantisce colloqui o assunzioni.
            </p>
          </div>
          <nav aria-label="Documenti legali">
            <ul className="flex flex-wrap gap-x-6 gap-y-2 text-[13px]">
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
            <p className="mt-3 text-[12px] text-ink-soft">
              © {new Date().getFullYear()} ApplyMe
            </p>
          </nav>
        </div>
      </footer>
    </main>
  );
}
