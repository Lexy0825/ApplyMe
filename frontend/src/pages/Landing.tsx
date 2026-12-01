import { useState } from "react";
import { ChevronDown } from "lucide-react";
import { Link } from "react-router-dom";
import { Badge } from "../components/Badge";
import { buttonClass } from "../components/Button";
import { PaletteMenu } from "../components/PalettePicker";
import { cn } from "../lib/cn";
import { useReveal } from "../lib/useReveal";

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

const dataPolicies = [
  {
    title: "Puoi cancellare tutto, davvero",
    body: "Dalle impostazioni esporti i tuoi dati in JSON oppure elimini account, CV, lettere e candidature. La cancellazione è immediata e non richiede di scrivere all'assistenza.",
  },
  {
    title: "Nessun invio automatico",
    body: 'Ogni candidatura richiede CV approvato, lettera approvata e un tuo clic esplicito. Non esiste una modalità "candidati a tutto".',
  },
  {
    title: "Nessuno scraping aggressivo",
    body: "Leggiamo solo fonti pubbliche che lo consentono, con link all'annuncio originale. Niente login automatici, CAPTCHA aggirati o rotazione di proxy.",
  },
  {
    title: "L'AI propone, tu approvi",
    body: "Il testo del CV viene inviato a un provider di modelli linguistici esterno per estrarre il profilo e preparare adattamento e lettera. Ogni modifica resta una proposta finché non la approvi.",
  },
];

const legalLinks = [
  { to: "/business", label: "Enti e scuole" },
  { to: "/privacy", label: "Privacy" },
  { to: "/termini", label: "Termini" },
  { to: "/cookie", label: "Cookie" },
];

/**
 * Immagine con ingombro riservato: mentre scarica mostra uno skeleton della
 * stessa altezza, poi sfuma dentro. Nessun salto di layout.
 */
function CardMedia({ src, alt }: { src: string; alt: string }) {
  const [loaded, setLoaded] = useState(false);

  return (
    <div className="relative mt-5 h-52 w-full overflow-hidden bg-rule/40">
      {loaded ? null : <div className="skeleton absolute inset-0" aria-hidden="true" />}
      <img
        src={src}
        alt={alt}
        loading="lazy"
        decoding="async"
        onLoad={() => setLoaded(true)}
        onError={() => setLoaded(true)}
        className={cn(
          "h-full w-full object-cover transition-[opacity,scale] duration-700 ease-out group-hover:scale-[1.03]",
          loaded ? "opacity-100" : "opacity-0",
        )}
      />
    </div>
  );
}

export default function Landing() {
  const [openPolicy, setOpenPolicy] = useState<number | null>(0);
  useReveal();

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
        data-reveal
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
          <div data-reveal>
            <h2 id="come-funziona" className="text-[clamp(24px,3vw,32px)] tracking-[-0.02em]">
              Come funziona
            </h2>
            <p className="mt-3 max-w-[58ch] text-[15px] leading-relaxed text-ink-soft">
              Quattro passi, tutti sotto il tuo controllo. Puoi fermarti a ogni passaggio.
            </p>
          </div>
          <ol className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {steps.map((step, index) => (
              <li
                key={step.title}
                data-reveal
                style={{ transitionDelay: `${index * 70}ms` }}
                className="border-t-2 border-ink pt-4"
              >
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
          <div data-reveal>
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
          </div>
          <div className="mt-8 grid gap-4 sm:grid-cols-2">
            {/* Il reveal sta sul contenitore: la card tiene la sua transizione hover. */}
            <div data-reveal className="h-full">
              <article className="group flex h-full flex-col overflow-hidden rounded-2xl border-2 border-ink bg-surface transition-[box-shadow,translate] duration-300 hover:-translate-y-1 hover:shadow-[0_24px_50px_-38px_rgba(0,0,0,0.55)] sm:min-h-[520px]">
                <div className="p-6 pb-0">
                  <p className="text-[11px] font-semibold uppercase tracking-[0.22em] text-ink-soft">
                    Per chi cerca lavoro
                  </p>
                  <h3 className="mt-3 font-serif text-[clamp(24px,3vw,30px)] leading-[1.1] tracking-[-0.03em] text-ink">
                    Sto cercando lavoro.
                  </h3>
                </div>
                <CardMedia
                  src="/images/candidato.jpg"
                  alt="Una persona sorridente al computer con il CV stampato accanto"
                />
                <div className="flex flex-1 flex-col p-6 pt-5">
                  <p className="flex-1 text-[14px] leading-relaxed text-ink-soft">
                    Carica il CV, trova gli annunci compatibili e prepara CV e lettera per la
                    posizione che scegli. Decidi tu cosa inviare.
                  </p>
                  <div className="mt-6 flex flex-col items-start gap-3 lg:flex-row lg:items-center lg:gap-x-5">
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
            </div>
            <div data-reveal style={{ transitionDelay: "90ms" }} className="h-full">
              <article className="group flex h-full flex-col overflow-hidden rounded-2xl border border-rule-strong bg-surface transition-[box-shadow,translate] duration-300 hover:-translate-y-1 hover:shadow-[0_24px_50px_-38px_rgba(0,0,0,0.55)] sm:min-h-[520px]">
                <div className="p-6 pb-0">
                  <p className="text-[11px] font-semibold uppercase tracking-[0.22em] text-ink-soft">
                    Per università, ITS e agenzie
                  </p>
                  <h3 className="mt-3 font-serif text-[clamp(24px,3vw,30px)] leading-[1.1] tracking-[-0.03em] text-ink">
                    Sono un&apos;agenzia o un&apos;università.
                  </h3>
                </div>
                <CardMedia
                  src="/images/agenzia.jpg"
                  alt="Un team di un'agenzia per il lavoro riunito attorno a un tavolo con i profili dei candidati"
                />
                <div className="flex flex-1 flex-col p-6 pt-5">
                  <p className="flex-1 text-[14px] leading-relaxed text-ink-soft">
                    Apri il portale enti: annunci, ricerca candidati con pre-filtri e shortlist
                    spiegata. Solo profili consensuali, mai CV privati.
                  </p>
                  <div className="mt-6 flex flex-col items-start gap-3 lg:flex-row lg:items-center lg:gap-x-5">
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
        </div>
      </section>

      <section
        aria-labelledby="i-tuoi-dati"
        data-tour="landing-dati"
        className="border-y border-rule bg-pop-soft"
      >
        <div className="mx-auto w-full max-w-[1080px] px-5 py-14 sm:px-8">
          <div data-reveal>
            <h2 id="i-tuoi-dati" className="text-[clamp(24px,3vw,32px)] tracking-[-0.02em]">
              I tuoi dati
            </h2>
            <p className="mt-3 max-w-[58ch] text-[15px] leading-relaxed text-ink-soft">
              Il CV è un documento personale. Qui non diventa un prodotto per qualcun altro: apri
              una voce per leggere i dettagli.
            </p>
          </div>
          <ul className="mt-8 grid gap-x-6 gap-y-6 sm:grid-cols-2 lg:grid-cols-4">
            {dataPolicies.map((policy, index) => {
              const open = openPolicy === index;
              const panelId = `dati-pannello-${index}`;
              const buttonId = `dati-voce-${index}`;

              return (
                <li
                  key={policy.title}
                  data-reveal
                  style={{ transitionDelay: `${index * 70}ms` }}
                  className="border-t-2 border-ink pt-4"
                >
                  <span className="font-sans text-[12px] font-semibold tabular-nums text-ink-soft">
                    0{index + 1}
                  </span>
                  <h3 className="mt-1">
                    <button
                      type="button"
                      id={buttonId}
                      aria-expanded={open}
                      aria-controls={panelId}
                      onClick={() => setOpenPolicy(open ? null : index)}
                      className="flex w-full items-start justify-between gap-3 text-left text-[17px] font-semibold tracking-[-0.01em] text-ink transition-colors hover:text-pop"
                    >
                      <span>{policy.title}</span>
                      <ChevronDown
                        aria-hidden="true"
                        className={cn(
                          "mt-1 size-4 shrink-0 text-ink-soft transition-transform duration-300",
                          open && "rotate-180",
                        )}
                      />
                    </button>
                  </h3>
                  <div
                    id={panelId}
                    role="region"
                    aria-labelledby={buttonId}
                    className="grid transition-[grid-template-rows] duration-300 ease-out"
                    style={{ gridTemplateRows: open ? "1fr" : "0fr" }}
                  >
                    <div className="overflow-hidden">
                      <p
                        className={cn(
                          "pt-2 text-[13.5px] leading-relaxed text-ink-soft transition-opacity duration-300",
                          open ? "opacity-100" : "opacity-0",
                        )}
                      >
                        {policy.body}
                      </p>
                    </div>
                  </div>
                </li>
              );
            })}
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
