import { useEffect, useState } from "react";
import {
  ArrowRight,
  Check,
  ClipboardList,
  FileCheck2,
  FileText,
  Mail,
  Scale,
  Search,
  Send,
  Undo2,
  UserRound,
} from "lucide-react";
import { Link } from "react-router-dom";
import { buttonClass } from "../components/Button";
import { PaletteMenu } from "../components/PalettePicker";
import { CANDIDATE_PLANS, ONE_OFF_PASS } from "../config/pricing";
import { SUPPORT_EMAIL, mailto } from "../config/contact";

type Stage = "lavoro" | "azienda" | null;

/** Portale aziende: stessa origine in produzione (`/portal`), altra porta in locale. */
const BUSINESS_URL =
  (import.meta.env.VITE_BUSINESS_PORTAL_URL as string | undefined) ??
  (import.meta.env.DEV ? "http://127.0.0.1:5174" : "/portal");

const reasons = [
  {
    icon: FileCheck2,
    title: "Nessun CV scartato per il formato",
    body: "Molti sistemi HR eliminano un CV solo perché il file non è quello che si aspettano. Qui no: leggiamo il documento e, se un dato non torna, lo vedi e lo correggi.",
  },
  {
    icon: ClipboardList,
    title: "Un questionario breve, se il recruiter lo chiede",
    body: "Quando l'azienda lo richiede, ricevi poche domande flash sulla candidatura. Servono a valutarti accanto ai CV simili con le stesse domande per tutti, non a scartarti.",
  },
  {
    icon: Scale,
    title: "L'AI non elimina nessuno",
    body: "Gli annunci restano aperti a tutti e ogni candidatura arriva. L'AI ordina soltanto le proposte, per far risparmiare tempo ai recruiter: è questo che ci tiene dentro l'AI Act.",
  },
];

const appLinks = [
  { to: "/ricerca", label: "Ricerca annunci", body: "Annunci compatibili con il tuo profilo.", icon: Search },
  { to: "/cv", label: "CV e versioni", body: "Il CV letto, corretto e adattato.", icon: FileText },
  { to: "/applicazioni", label: "Candidature", body: "Cosa hai inviato e a chi.", icon: Send },
  { to: "/profilo", label: "Profilo", body: "Esperienze, competenze e fonti.", icon: UserRound },
];

const PASS_ID = "pass";

const legalLinks = [
  { to: "/privacy", label: "Privacy" },
  { to: "/termini", label: "Termini" },
  { to: "/cookie", label: "Cookie" },
  { to: "/ai-act", label: "AI Act" },
];

export default function Landing() {
  const [stage, setStage] = useState<Stage>(null);
  const [entered, setEntered] = useState(false);
  // A sliding finito il pannello escluso sparisce del tutto: nessun testo nascosto.
  const [collapsed, setCollapsed] = useState(false);
  const [hover, setHover] = useState<Stage>(null);
  const [planId, setPlanId] = useState<string>(CANDIDATE_PLANS[0].id);

  // Il pannello azienda porta al portale B2B: prima la schermata prende il
  // colore del lato, poi parte il cambio di pagina.
  useEffect(() => {
    if (stage !== "azienda") return;
    const timer = window.setTimeout(() => window.location.assign(BUSINESS_URL), 1000);
    return () => window.clearTimeout(timer);
  }, [stage]);

  useEffect(() => {
    if (!stage) {
      setCollapsed(false);
      return;
    }
    const timer = window.setTimeout(() => setCollapsed(true), 740);
    return () => window.clearTimeout(timer);
  }, [stage]);

  // Il pannello "cerco lavoro": prima lo schermo prende tutto il colore del
  // lato con la scritta su una riga, poi entra la pagina con la top-nav.
  useEffect(() => {
    if (stage !== "lavoro") return;
    const timer = window.setTimeout(() => {
      setEntered(true);
      window.scrollTo({ top: 0 });
    }, 1000);
    return () => window.clearTimeout(timer);
  }, [stage]);

  const growth = (side: Exclude<Stage, null>) => {
    if (stage) return stage === side ? 1 : 0;
    if (hover === side) return 1.45;
    if (hover) return 0.55;
    return 1;
  };

  // Su mobile i pannelli sono due fasce: quello scelto prende tutto lo schermo.
  const mobileStage = (side: Exclude<Stage, null>) => {
    if (!stage) return "";
    if (stage !== side && collapsed) return " hidden";
    return stage === side ? " max-sm:min-h-[100dvh]" : " max-sm:hidden";
  };

  // Il pannello lasciato indietro si chiude fino a zero: niente striscia di
  // padding che resta visibile nella schermata a colore pieno.
  const collapse = (side: Exclude<Stage, null>) =>
    stage && stage !== side ? 0 : undefined;

  const chosenPlan =
    planId === PASS_ID ? ONE_OFF_PASS : CANDIDATE_PLANS.find((plan) => plan.id === planId);

  return (
    <main className="min-h-dvh bg-paper">
      <style>{`
        @keyframes am-fade-in { from { opacity: 0; transform: translateY(-8px); } to { opacity: 1; transform: none; } }
        @keyframes am-fade-up { from { opacity: 0; transform: translateY(14px); } to { opacity: 1; transform: none; } }
        .am-fade-in { animation: am-fade-in 640ms cubic-bezier(0.22, 0.61, 0.36, 1) both; }
        .am-fade-up { animation: am-fade-up 720ms cubic-bezier(0.22, 0.61, 0.36, 1) both; }
        @media (prefers-reduced-motion: reduce) {
          .am-fade-in, .am-fade-up { animation: none; }
          .am-panel { transition: none; }
        }
      `}</style>

      {entered ? null : (
      <section
        data-tour="landing-scelta"
        aria-label="Scegli il tuo percorso"
        className="relative flex min-h-[100dvh] w-full flex-col overflow-hidden sm:flex-row"
      >
        <p className="pointer-events-none absolute right-5 top-5 z-20 text-[20px] font-bold tracking-tight text-paper sm:right-8 sm:top-7">
          applyme<span className="text-marker">.</span>
        </p>

        <button
          type="button"
          onClick={() => setStage("lavoro")}
          onPointerEnter={(event) => {
            if (event.pointerType === "mouse" && window.innerWidth >= 640) setHover("lavoro");
          }}
          onPointerLeave={() => setHover(null)}
          aria-label="Sto cercando lavoro: entra nel sito per chi cerca lavoro"
          className={`am-panel group relative flex min-h-[50dvh] min-w-0 basis-0 flex-col justify-center overflow-hidden bg-pop px-6 py-16 text-left text-paper transition-[flex-grow,padding] duration-700 ease-out [container-type:inline-size] sm:min-h-[100dvh] sm:px-12${mobileStage("lavoro")}`}
          style={{ flexGrow: growth("lavoro"), paddingInline: collapse("lavoro") }}
        >
          <span className="pointer-events-none absolute inset-0 bg-gradient-to-t from-black/25 to-transparent opacity-0 transition-opacity duration-500 group-hover:opacity-100" aria-hidden />
          {stage === "lavoro" ? (
            <>
              <h1 className="whitespace-nowrap font-sans text-[clamp(22px,4.6vw,76px)] font-semibold leading-[1] tracking-[-0.045em]">
                STO CERCANDO LAVORO
              </h1>
              <p className="am-fade-up mt-5 max-w-[46ch] text-[clamp(13px,1.35vw,16px)] leading-relaxed text-paper/85">
                ApplyMe legge il tuo CV, trova gli annunci compatibili e prepara CV e lettera. Ogni
                candidatura parte solo con il tuo clic.
              </p>
            </>
          ) : (
            <h1 className="font-sans text-[clamp(40px,11vw,110px)] font-semibold leading-[0.92] tracking-[-0.05em] sm:text-[clamp(26px,16.4cqw,120px)]">
              STO
              <br />
              CERCANDO
              <br />
              LAVORO
            </h1>
          )}
          <span className="mt-7 inline-flex items-center gap-2 text-[13px] font-semibold uppercase tracking-[0.18em] text-paper/70 transition-opacity duration-300 group-hover:text-paper">
            Entra <ArrowRight size={16} aria-hidden />
          </span>
        </button>

        <button
          type="button"
          onClick={() => setStage("azienda")}
          onPointerEnter={(event) => {
            if (event.pointerType === "mouse" && window.innerWidth >= 640) setHover("azienda");
          }}
          onPointerLeave={() => setHover(null)}
          aria-label="Sono un'azienda o una società: vai ad ApplyMe for Business"
          className={`am-panel group relative flex min-h-[50dvh] min-w-0 basis-0 flex-col justify-center overflow-hidden bg-ink px-6 py-16 text-left text-paper transition-[flex-grow,padding] duration-700 ease-out [container-type:inline-size] sm:min-h-[100dvh] sm:px-12${mobileStage("azienda")}`}
          style={{ flexGrow: growth("azienda"), paddingInline: collapse("azienda") }}
        >
          <span className="pointer-events-none absolute inset-0 bg-gradient-to-t from-white/10 to-transparent opacity-0 transition-opacity duration-500 group-hover:opacity-100" aria-hidden />
          {stage === "azienda" ? (
            <>
              <h1 className="whitespace-nowrap font-sans text-[clamp(14px,4.2vw,58px)] font-semibold leading-[1] tracking-[-0.045em]">
                SONO UNA AZIENDA / SOCIETÀ
              </h1>
              <p className="am-fade-up mt-5 max-w-[52ch] text-[clamp(13px,1.35vw,16px)] leading-relaxed text-paper/85">
                ApplyMe for Business: carichi l&apos;annuncio, ricevi una shortlist spiegata e
                contatti solo i candidati che accettano.
              </p>
            </>
          ) : (
            <h1 className="font-sans text-[clamp(20px,10.8cqw,96px)] font-semibold leading-[0.94] tracking-[-0.05em]">
              <span className="block whitespace-nowrap">SONO</span>
              <span className="block whitespace-nowrap">UNA</span>
              <span className="block whitespace-nowrap">AZIENDA / SOCIETÀ</span>
            </h1>
          )}
          <span className="mt-7 inline-flex items-center gap-2 text-[13px] font-semibold uppercase tracking-[0.18em] text-paper/70 transition-opacity duration-300 group-hover:text-paper">
            Entra <ArrowRight size={16} aria-hidden />
          </span>
        </button>
      </section>
      )}

      {entered ? (
        <div className="bg-paper">
          <nav
            aria-label="Sezioni del sito"
            className="am-fade-in sticky top-0 z-30 border-b border-rule bg-paper/90 backdrop-blur"
          >
            <div className="mx-auto flex w-full max-w-[1080px] flex-wrap items-center gap-x-6 gap-y-3 px-5 py-4 sm:px-8">
              <span className="font-sans text-[19px] font-bold tracking-tight text-ink">
                ApplyMe<span className="text-pop">.</span>
              </span>
              <ul className="flex flex-1 flex-wrap items-center gap-x-5 gap-y-2 text-[13px] font-medium text-ink-soft">
                <li>
                  <a href="#perche" className="hover:text-ink">
                    Perché sceglierci
                  </a>
                </li>
                <li>
                  <a href="#prezzi" className="hover:text-ink">
                    Prezzi
                  </a>
                </li>
                <li>
                  <a href="#app" className="hover:text-ink">
                    Vai alla app
                  </a>
                </li>
                <li>
                  <a href="#contatti" className="hover:text-ink">
                    Contatti
                  </a>
                </li>
              </ul>
              <div className="flex items-center gap-2">
                <PaletteMenu />
                <Link to="/accedi" className={buttonClass({ variant: "ghost", size: "sm" })}>
                  Accedi
                </Link>
                <Link to="/iscriviti" className={buttonClass({ size: "sm" })}>
                  Crea account
                </Link>
                <button
                  type="button"
                  onClick={() => {
                    setStage(null);
                    setEntered(false);
                    window.scrollTo({ top: 0 });
                  }}
                  className="inline-flex items-center gap-1.5 rounded-full border border-rule px-3 py-1.5 text-[12px] font-medium text-ink-soft hover:border-ink hover:text-ink"
                >
                  <Undo2 size={13} aria-hidden /> Cambia percorso
                </button>
              </div>
            </div>
          </nav>

          <section
            id="perche"
            aria-labelledby="perche-title"
            className="mx-auto w-full max-w-[1080px] scroll-mt-24 px-5 py-16 sm:px-8 sm:py-20"
          >
            <p className="text-[11px] font-semibold uppercase tracking-[0.22em] text-ink-soft">
              Perché scegliersi
            </p>
            <h2
              id="perche-title"
              className="mt-4 max-w-[22ch] text-[clamp(28px,4vw,44px)] leading-[1.05] tracking-[-0.03em]"
            >
              Tre cose che gli altri strumenti non fanno.
            </h2>
            <div className="mt-10 grid gap-6 sm:grid-cols-3">
              {reasons.map((reason, index) => {
                const Icon = reason.icon;
                return (
                  <article
                    key={reason.title}
                    className="am-fade-up flex flex-col border-t-2 border-ink pt-5"
                    style={{ animationDelay: `${index * 90}ms` }}
                  >
                    <span className="inline-flex size-11 items-center justify-center rounded-full bg-pop-soft text-pop">
                      <Icon size={20} aria-hidden />
                    </span>
                    <h3 className="mt-4 text-[17px] font-semibold tracking-[-0.01em] text-ink">
                      {reason.title}
                    </h3>
                    <p className="mt-2.5 text-[13.5px] leading-relaxed text-ink-soft">{reason.body}</p>
                  </article>
                );
              })}
            </div>
          </section>

          <section
            id="prezzi"
            aria-labelledby="prezzi-title"
            className="scroll-mt-24 border-y border-rule bg-surface"
          >
            <div className="mx-auto w-full max-w-[1080px] px-5 py-16 sm:px-8 sm:py-20">
              <p className="text-[11px] font-semibold uppercase tracking-[0.22em] text-ink-soft">
                Prezzi
              </p>
              <h2
                id="prezzi-title"
                className="mt-4 max-w-[24ch] text-[clamp(28px,4vw,44px)] leading-[1.05] tracking-[-0.03em]"
              >
                Scegli il pacchetto che ti serve.
              </h2>
              <p className="mt-3 max-w-[62ch] text-[14.5px] leading-relaxed text-ink-soft">
                Prezzi di lancio, IVA inclusa. Il piano Free è attivo subito; i piani a pagamento si
                attivano con il lancio. Nessun rinnovo automatico.
              </p>

              <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4" role="group" aria-label="Pacchetti">
                {CANDIDATE_PLANS.map((plan) => {
                  const selected = planId === plan.id;
                  return (
                    <button
                      key={plan.id}
                      type="button"
                      aria-pressed={selected}
                      onClick={() => setPlanId(plan.id)}
                      className={`flex flex-col rounded-2xl border p-5 text-left transition-[border-color,box-shadow,translate] duration-300 ${
                        selected
                          ? "-translate-y-1 border-ink bg-ink text-paper shadow-[0_24px_50px_-38px_rgba(0,0,0,0.55)]"
                          : "border-rule bg-paper hover:-translate-y-0.5 hover:border-ink"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span
                          className={`text-[11px] font-semibold uppercase tracking-[0.16em] ${
                            selected ? "text-paper/70" : "text-ink-soft"
                          }`}
                        >
                          {plan.name}
                        </span>
                        {selected ? (
                          <Check size={15} aria-hidden className="text-marker" />
                        ) : null}
                      </div>
                      <span className="mt-3 text-[30px] font-semibold leading-none tracking-[-0.03em] tabular-nums">
                        {plan.priceLabel}
                      </span>
                      <span
                        className={`mt-1.5 text-[12px] ${
                          selected ? "text-paper/65" : "text-ink-soft"
                        }`}
                      >
                        {plan.period}
                      </span>
                      <span
                        className={`mt-3 text-[12.5px] leading-relaxed ${
                          selected ? "text-paper/85" : "text-ink-soft"
                        }`}
                      >
                        {plan.tagline}
                      </span>
                      <ul className="mt-4 flex-1 space-y-2 text-[12.5px] leading-snug">
                        {plan.features.slice(0, 4).map((feature) => (
                          <li key={feature} className="flex gap-2">
                            <Check
                              size={14}
                              aria-hidden
                              className={`mt-0.5 shrink-0 ${selected ? "text-marker" : "text-ink"}`}
                            />
                            <span className={selected ? "text-paper/80" : "text-ink-soft"}>
                              {feature}
                            </span>
                          </li>
                        ))}
                      </ul>
                    </button>
                  );
                })}

                <button
                  type="button"
                  aria-pressed={planId === PASS_ID}
                  onClick={() => setPlanId(PASS_ID)}
                  className={`flex flex-col rounded-2xl border p-5 text-left transition-[border-color,box-shadow,translate] duration-300 ${
                    planId === PASS_ID
                      ? "-translate-y-1 border-pop bg-pop-soft"
                      : "border-pop/30 bg-pop-soft/50 hover:-translate-y-0.5 hover:border-pop"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[11px] font-semibold uppercase tracking-[0.16em] text-ink-soft">
                      Per 30 giorni
                    </span>
                    {planId === PASS_ID ? (
                      <Check size={15} aria-hidden className="text-pop" />
                    ) : null}
                  </div>
                  <span className="mt-3 text-[30px] font-semibold leading-none tracking-[-0.03em] tabular-nums text-ink">
                    {ONE_OFF_PASS.priceLabel}
                  </span>
                  <span className="mt-1.5 text-[12px] text-ink-soft">{ONE_OFF_PASS.period}</span>
                  <span className="mt-3 text-[12.5px] leading-relaxed text-ink-soft">
                    {ONE_OFF_PASS.name}: i crediti di Premium per un mese, senza abbonamento.
                  </span>
                  <ul className="mt-4 flex-1 space-y-2 text-[12.5px] leading-snug">
                    {ONE_OFF_PASS.features.slice(0, 4).map((feature) => (
                      <li key={feature} className="flex gap-2">
                        <Check size={14} aria-hidden className="mt-0.5 shrink-0 text-ink" />
                        <span className="text-ink-soft">{feature}</span>
                      </li>
                    ))}
                  </ul>
                </button>
              </div>

              <div className="mt-7 flex flex-wrap items-center gap-4">
                <Link
                  to="/iscriviti"
                  className={buttonClass({ className: "h-12 px-6 text-[15px]" })}
                >
                  Continua con {chosenPlan?.name ?? "Free"} <ArrowRight size={16} aria-hidden />
                </Link>
                <span className="text-[12.5px] text-ink-soft">
                  Nessuna carta richiesta per iniziare.
                </span>
              </div>
            </div>
          </section>

          <section
            id="app"
            aria-labelledby="app-title"
            className="mx-auto w-full max-w-[1080px] scroll-mt-24 px-5 py-16 sm:px-8 sm:py-20"
          >
            <p className="text-[11px] font-semibold uppercase tracking-[0.22em] text-ink-soft">
              Vai alla app
            </p>
            <h2
              id="app-title"
              className="mt-4 max-w-[24ch] text-[clamp(28px,4vw,44px)] leading-[1.05] tracking-[-0.03em]"
            >
              Tutto quello che serve dopo l&apos;accesso.
            </h2>
            <div className="mt-8 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {appLinks.map((item) => {
                const Icon = item.icon;
                return (
                  <Link
                    key={item.to}
                    to={item.to}
                    className="group flex min-h-[150px] flex-col justify-between rounded-2xl border border-rule bg-surface p-5 transition-[border-color,translate] duration-300 hover:-translate-y-0.5 hover:border-ink"
                  >
                    <Icon size={20} aria-hidden className="text-pop" />
                    <span>
                      <span className="block text-[14.5px] font-semibold text-ink">{item.label}</span>
                      <span className="mt-1 block text-[12.5px] leading-relaxed text-ink-soft">
                        {item.body}
                      </span>
                    </span>
                  </Link>
                );
              })}
            </div>
            <div className="mt-6 flex flex-wrap items-center gap-4">
              <Link to="/accedi" className={buttonClass({ className: "h-12 px-6 text-[15px]" })}>
                Apri l&apos;app <ArrowRight size={16} aria-hidden />
              </Link>
              <Link to="/iscriviti" className="text-[13px] font-medium text-ink-soft underline underline-offset-4 hover:text-ink">
                Non hai un account? Iscriviti
              </Link>
            </div>
          </section>

          <section
            id="contatti"
            aria-labelledby="contatti-title"
            className="scroll-mt-24 border-y border-rule bg-pop-soft"
          >
            <div className="mx-auto w-full max-w-[1080px] px-5 py-16 sm:px-8 sm:py-20">
              <h2
                id="contatti-title"
                className="max-w-[26ch] text-[clamp(26px,3.6vw,38px)] leading-[1.08] tracking-[-0.03em]"
              >
                Una domanda? Scrivici.
              </h2>
              <p className="mt-3 max-w-[58ch] text-[14.5px] leading-relaxed text-ink-soft">
                Rispondiamo alle email entro due giorni lavorativi. Se sei un ente, una scuola o
                un&apos;agenzia, c&apos;è il modulo dedicato.
              </p>
              <div className="mt-6 flex flex-wrap items-center gap-3">
                <a
                  href={mailto(SUPPORT_EMAIL, "Domanda su ApplyMe")}
                  className={buttonClass({ className: "h-11 px-5" })}
                >
                  <Mail size={16} aria-hidden /> Scrivi al team
                </a>
                <Link to="/business" className={buttonClass({ variant: "secondary", className: "h-11 px-5" })}>
                  Modulo per enti e scuole
                </Link>
              </div>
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
        </div>
      ) : null}
    </main>
  );
}
