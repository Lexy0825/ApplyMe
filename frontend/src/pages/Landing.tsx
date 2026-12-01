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

      <section aria-labelledby="due-percorsi" className="bg-paper">
        <div className="mx-auto w-full max-w-[1080px] px-5 py-14 sm:px-8">
          <h2
            id="due-percorsi"
            className="text-[clamp(24px,3vw,32px)] tracking-[-0.02em]"
          >
            Da dove vuoi iniziare?
          </h2>
          <p className="mt-3 max-w-[58ch] text-[15px] leading-relaxed text-ink-soft">
            Due percorsi separati, con strumenti e account diversi. Scegli quello che ti
            riguarda.
          </p>
          <div className="mt-8 grid gap-4 sm:grid-cols-2">
            <article className="flex flex-col overflow-hidden rounded-2xl border-2 border-ink bg-surface sm:min-h-[520px]">
              <div className="p-6 pb-0">
                <p className="text-[11px] font-semibold uppercase tracking-[0.22em] text-ink-soft">
                  Per chi cerca lavoro
                </p>
                <h3 className="mt-3 font-serif text-[clamp(24px,3vw,30px)] leading-[1.1] tracking-[-0.03em] text-ink">
                  Sto cercando lavoro.
                </h3>
              </div>
              <img
                src="/images/candidato.jpg"
                alt="Una persona sorridente al computer con il CV stampato accanto"
                loading="lazy"
                className="mt-5 h-52 w-full object-cover"
              />
              <div className="flex flex-1 flex-col p-6 pt-5">
                <p className="flex-1 text-[14px] leading-relaxed text-ink-soft">
                  Carica il CV, trova gli annunci compatibili e prepara CV e lettera per la
                  posizione che scegli. Decidi tu cosa inviare.
                </p>
                <div className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-3">
                  <Link to="/iscriviti" className={buttonClass({ size: "sm" })}>
                    Crea il tuo account
                  </Link>
                  <Link
                    to="/accedi"
                    className="text-[13px] font-medium text-ink-soft underline underline-offset-4 hover:text-ink"
                  >
                    Ho già un account
                  </Link>
                </div>
              </div>
            </article>
            <article className="flex flex-col overflow-hidden rounded-2xl border border-rule-strong bg-surface sm:min-h-[520px]">
              <div className="p-6 pb-0">
                <p className="text-[11px] font-semibold uppercase tracking-[0.22em] text-ink-soft">
                  Per università, ITS e agenzie
                </p>
                <h3 className="mt-3 font-serif text-[clamp(24px,3vw,30px)] leading-[1.1] tracking-[-0.03em] text-ink">
                  Sono un&apos;agenzia o un&apos;università.
                </h3>
              </div>
              <img
                src="/images/agenzia.jpg"
                alt="Un team di un'agenzia per il lavoro riunito attorno a un tavolo con i profili dei candidati"
                loading="lazy"
                className="mt-5 h-52 w-full object-cover"
              />
              <div className="flex flex-1 flex-col p-6 pt-5">
                <p className="flex-1 text-[14px] leading-relaxed text-ink-soft">
                  Apri il portale enti: annunci, ricerca candidati con pre-filtri e shortlist
                  spiegata. Solo profili consensuali, mai CV privati.
                </p>
                <div className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-3">
                  <a
                    href="/portal"
                    className={buttonClass({ variant: "secondary", size: "sm" })}
                  >
                    Entra nel portale enti
                  </a>
                  <Link
                    to="/business"
                    className="text-[13px] font-medium text-ink-soft underline underline-offset-4 hover:text-ink"
                  >
                    Piani per enti e scuole
                  </Link>
                </div>
              </div>
            </article>
          </div>
        </div>
      </section>

      <section
        aria-labelledby="i-tuoi-dati"
        data-tour="landing-dati"
        className="border-y border-rule bg-surface"
      >
        <div className="mx-auto w-full max-w-[1080px] px-5 py-14 text-center sm:px-8">
          <h2 id="i-tuoi-dati" className="text-[clamp(24px,3vw,32px)] tracking-[-0.02em]">
            I tuoi dati
          </h2>
          <p className="mx-auto mt-3 max-w-[52ch] text-[15px] leading-relaxed text-ink-soft">
            Il CV è un documento personale. Qui non diventa un prodotto per qualcun altro.
          </p>
          <ul className="mx-auto mt-10 max-w-[760px] space-y-6">
            <li className="border-t border-rule pt-5">
              <p className="text-[15px] font-semibold text-ink">Puoi cancellare tutto, davvero</p>
              <p className="mx-auto mt-1.5 max-w-[64ch] text-[14px] leading-relaxed text-ink-soft">
                Dalle impostazioni esporti i tuoi dati in JSON oppure elimini account, CV, lettere
                e candidature. La cancellazione è immediata e non richiede di scrivere
                all&apos;assistenza.
              </p>
            </li>
            <li className="border-t border-rule pt-5">
              <p className="text-[15px] font-semibold text-ink">Nessun invio automatico</p>
              <p className="mx-auto mt-1.5 max-w-[64ch] text-[14px] leading-relaxed text-ink-soft">
                Ogni candidatura richiede CV approvato, lettera approvata e un tuo clic esplicito.
                Non esiste una modalità &quot;candidati a tutto&quot;.
              </p>
            </li>
            <li className="border-t border-rule pt-5">
              <p className="text-[15px] font-semibold text-ink">Nessuno scraping aggressivo</p>
              <p className="mx-auto mt-1.5 max-w-[64ch] text-[14px] leading-relaxed text-ink-soft">
                Leggiamo solo fonti pubbliche che lo consentono, con link all&apos;annuncio
                originale. Niente login automatici, CAPTCHA aggirati o rotazione di proxy.
              </p>
            </li>
            <li className="border-t border-rule pt-5">
              <p className="text-[15px] font-semibold text-ink">
                L&apos;AI propone, tu approvi
              </p>
              <p className="mx-auto mt-1.5 max-w-[64ch] text-[14px] leading-relaxed text-ink-soft">
                Il testo del CV viene inviato a un provider di modelli linguistici esterno per
                estrarre il profilo e preparare adattamento e lettera. Ogni modifica resta una
                proposta finché non la approvi.
              </p>
            </li>
          </ul>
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
