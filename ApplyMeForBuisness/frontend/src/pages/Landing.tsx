import { useEffect, useState } from "react";
import {
  ArrowRight,
  CalendarClock,
  ClipboardList,
  FileCheck2,
  Mail,
  Scale,
  Undo2,
} from "lucide-react";
import { Link } from "react-router-dom";
import { PLANS, ROW_LABELS } from "../config/plans";
import { SALES_EMAIL, mailto } from "../config/contact";

type Stage = "lavoro" | "azienda" | null;

/** Sito consumer: "/" in produzione, altra porta in locale. */
const CONSUMER_URL =
  (import.meta.env.VITE_CONSUMER_URL as string | undefined) ??
  (import.meta.env.DEV ? "http://127.0.0.1:5173" : "/");

const reasons = [
  {
    icon: FileCheck2,
    title: "Nessun CV eliminato per il formato",
    body: "I sistemi HR classici rifiutano un curriculum solo perché il file non è quello previsto. Qui il documento viene letto e i dati mancanti si vedono con un'icona: il candidato non viene buttato via.",
  },
  {
    icon: ClipboardList,
    title: "Un questionario breve, su richiesta",
    body: "Se lo chiedi, inviamo al candidato poche domande flash sulla posizione. Lo stesso questionario per tutti i profili simili, così il confronto è omogeneo e non dipende da come è scritto il CV.",
  },
  {
    icon: Scale,
    title: "L'AI non elimina nessuno",
    body: "Tutti vedono gli annunci e possono candidarsi. L'AI non scarta: ordina i profili per far risparmiare tempo ai tuoi HR. Questo è il motivo per cui la soluzione resta conforme all'AI Act.",
  },
];

export default function Landing() {
  const [stage, setStage] = useState<Stage>(null);
  const [entered, setEntered] = useState(false);
  // A sliding finito il pannello escluso sparisce del tutto.
  const [collapsed, setCollapsed] = useState(false);
  const [hover, setHover] = useState<Stage>(null);

  useEffect(() => {
    if (stage !== "lavoro") return;
    const timer = window.setTimeout(() => window.location.assign(CONSUMER_URL), 1000);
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

  // Prima lo schermo prende tutto il colore del lato, poi entra la pagina con
  // la top-nav che compare in dissolvenza.
  useEffect(() => {
    if (stage !== "azienda") return;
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
    if (stage !== side) return collapsed ? " sp-panel-gone sp-panel-collapsed" : " sp-panel-collapsed";
    return " sp-panel-full";
  };

  const markColor =
    stage === "lavoro" ? "var(--forest)" : stage === "azienda" ? "var(--surface)" : "";

  return (
    <div className="sp-root">
      {entered ? null : (
      <section className="sp-hero" aria-label="Scegli il tuo percorso">
        <p className={`sp-mark ${markColor ? "" : "sp-mark-auto"}`} style={markColor ? { color: markColor } : undefined}>
          applyme<span aria-hidden>.</span>
        </p>

        <button
          type="button"
          className={`sp-panel sp-panel-left${mobileStage("lavoro")}`}
          style={{ flexGrow: growth("lavoro") }}
          onClick={() => setStage("lavoro")}
          onPointerEnter={(event) => {
            if (event.pointerType === "mouse" && window.innerWidth >= 760) setHover("lavoro");
          }}
          onPointerLeave={() => setHover(null)}
          aria-label="Sto cercando lavoro: vai al sito per chi cerca lavoro"
        >
          {stage === "lavoro" ? (
            <>
              <h1 className="sp-title sp-title-solo">STO CERCANDO LAVORO</h1>
              <p className="sp-lede">
                ApplyMe legge il CV, trova gli annunci compatibili e prepara CV e lettera sotto il
                tuo controllo.
              </p>
            </>
          ) : (
            <h1 className="sp-title">
              STO
              <br />
              CERCANDO
              <br />
              LAVORO
            </h1>
          )}
          <span className="sp-enter">
            Entra <ArrowRight size={16} aria-hidden />
          </span>
        </button>

        <button
          type="button"
          className={`sp-panel sp-panel-right${mobileStage("azienda")}`}
          style={{ flexGrow: growth("azienda") }}
          onClick={() => setStage("azienda")}
          onPointerEnter={(event) => {
            if (event.pointerType === "mouse" && window.innerWidth >= 760) setHover("azienda");
          }}
          onPointerLeave={() => setHover(null)}
          aria-label="Sono un'azienda o una società: scopri ApplyMe for Business"
        >
          {stage === "azienda" ? (
            <>
              <h1 className="sp-title sp-title-solo sp-title-solo-wide">SONO UNA AZIENDA / SOCIETÀ</h1>
              <p className="sp-lede">
                ApplyMe for Business: shortlist spiegata, profili che hanno dato il consenso e
                contatti solo se il candidato accetta.
              </p>
            </>
          ) : (
            <h1 className="sp-title sp-title-wide">
              <span>SONO</span>
              <span>UNA</span>
              <span>AZIENDA / SOCIETÀ</span>
            </h1>
          )}
          <span className="sp-enter">
            Entra <ArrowRight size={16} aria-hidden />
          </span>
        </button>
      </section>
      )}

      {entered ? (
        <div className="sp-page">
          <nav className="sp-nav sp-fade-in" aria-label="Sezioni del sito">
            <span className="sp-brand">
              ApplyMe <b>for Business</b>
            </span>
            <ul className="sp-nav-links">
              <li>
                <a href="#perche">Perché sceglierci</a>
              </li>
              <li>
                <a href="#prezzi">Prezzi</a>
              </li>
              <li>
                <a href="#contatti">Contatti</a>
              </li>
            </ul>
            <div className="sp-nav-actions">
              <Link to="/accedi" className="sp-ghost">
                Accedi
              </Link>
              <Link to="/iscriviti" className="button button-small">
                Richiedi accesso
              </Link>
              <button
                type="button"
                className="sp-ghost"
                onClick={() => {
                  setStage(null);
                  setEntered(false);
                  window.scrollTo({ top: 0 });
                }}
              >
                <Undo2 size={13} aria-hidden /> Cambia percorso
              </button>
            </div>
          </nav>

          <section id="perche" className="sp-section" aria-labelledby="perche-title">
            <p className="eyebrow">Perché sceglierci</p>
            <h2 id="perche-title">Tre differenze che contano in selezione.</h2>
            <div className="sp-reasons">
              {reasons.map((reason, index) => {
                const Icon = reason.icon;
                return (
                  <article
                    key={reason.title}
                    className="sp-reason sp-fade-up"
                    style={{ animationDelay: `${index * 90}ms` }}
                  >
                    <span className="sp-icon">
                      <Icon size={20} aria-hidden />
                    </span>
                    <h3>{reason.title}</h3>
                    <p>{reason.body}</p>
                  </article>
                );
              })}
            </div>
          </section>

          <section id="prezzi" className="sp-section sp-section-band" aria-labelledby="prezzi-title">
            <p className="eyebrow">Listino</p>
            <h2 id="prezzi-title">Il prezzo segue il volume di selezione.</h2>
            <p className="sp-sub">
              Quattro piani, IVA esclusa, che cambiano per posizioni aperte, candidature per run,
              run di matching, richieste di contatto e recruiter.
            </p>
            <div className="sp-plan-grid">
              {PLANS.map((plan) => (
                <article key={plan.id} className={plan.highlight ? "sp-plan sp-plan-featured" : "sp-plan"}>
                  <div className="sp-plan-head">
                    <h3>{plan.name}</h3>
                    {plan.highlight ? <span className="sp-badge">Consigliato</span> : null}
                  </div>
                  <p className="sp-price">{plan.price}</p>
                  <p className="sp-cadence">{plan.cadence}</p>
                  <dl className="sp-limits">
                    {ROW_LABELS.map((label, index) => (
                      <div key={label}>
                        <dt>{label}</dt>
                        <dd>{plan.limits[index]}</dd>
                      </div>
                    ))}
                  </dl>
                </article>
              ))}
            </div>
            <Link to="/prezzi" className="text-link sp-more">
              Confronto completo e domande frequenti <ArrowRight size={14} aria-hidden />
            </Link>
          </section>

          <section id="contatti" className="sp-section" aria-labelledby="contatti-title">
            <p className="eyebrow">Contatti</p>
            <h2 id="contatti-title">Parliamo della tua selezione.</h2>
            <p className="sp-sub">
              Scriviamo o ci sentiamo per 30 minuti: vediamo una posizione vera e la shortlist
              spiegata, con i tuoi requisiti. La verifica dell&apos;azienda non ha costi.
            </p>
            <div className="sp-actions">
              <a
                href={mailto(SALES_EMAIL, "Informazioni ApplyMe for Business")}
                className="button button-large"
              >
                <Mail size={16} aria-hidden /> Scrivi al team di vendita
              </a>
              <a
                href={mailto(
                  SALES_EMAIL,
                  "Prenota un colloquio ApplyMe for Business",
                  "Indica due fasce orarie che ti vanno bene per un colloquio di 30 minuti.",
                )}
                className="button button-secondary button-large"
              >
                <CalendarClock size={16} aria-hidden /> Prenota un colloquio
              </a>
            </div>
          </section>

          <footer className="sp-footer">
            <div>
              <p className="sp-brand">
                ApplyMe <b>for Business</b>
              </p>
              <p className="quiet small">
                Matching consensuale · Dati aziendali verificati · Italia
              </p>
            </div>
            <ul className="sp-foot-links">
              <li>
                <Link to="/prezzi">Prezzi</Link>
              </li>
              <li>
                <Link to="/compliance">Compliance</Link>
              </li>
              <li>
                <Link to="/derisk">Valutazione dei rischi</Link>
              </li>
              <li>
                <a href={mailto(SALES_EMAIL, "Informazioni ApplyMe for Business")}>{SALES_EMAIL}</a>
              </li>
            </ul>
            <p className="quiet small">© {new Date().getFullYear()} ApplyMe</p>
          </footer>
        </div>
      ) : null}

      <style>{`
        .sp-root { min-height: 100dvh; background: var(--paper); }

        .sp-hero { position: relative; display: flex; width: 100%; min-height: 100dvh; overflow: hidden; }
        .sp-mark {
          position: absolute; top: 1.1rem; right: 1.4rem; z-index: 5; margin: 0;
          font-family: var(--font-sans); font-size: 1.15rem; font-weight: 700; letter-spacing: -0.02em;
        }
        /* Su desktop il nome cade sul pannello scuro, su mobile su quello chiaro. */
        .sp-mark-auto { color: var(--surface); }
        .sp-mark span { color: var(--lime-deep); }

        .sp-panel {
          position: relative; display: flex; flex-direction: column; justify-content: center;
          flex: 1 1 0; min-width: 0; overflow: hidden; container-type: inline-size;
          padding: clamp(1.5rem, 4vw, 4rem); border: 0; text-align: left;
          font: inherit; cursor: pointer;
          transition: flex-grow 720ms cubic-bezier(0.22, 0.61, 0.36, 1), padding 720ms cubic-bezier(0.22, 0.61, 0.36, 1);
        }
        /* Pannello che si chiude: il padding sparisce, così resta solo il lato scelto. */
        .sp-panel-collapsed { padding-left: 0; padding-right: 0; }
        /* A sliding finito il pannello escluso non esiste più nel layout. */
        .sp-panel-gone { display: none; }
        .sp-panel-left { background: var(--lime); color: var(--forest); }
        .sp-panel-right { background: var(--forest); color: var(--surface); }
        .sp-panel::after {
          content: ""; position: absolute; inset: 0; pointer-events: none;
          background: linear-gradient(to top, rgba(0, 0, 0, 0.12), transparent 55%);
          opacity: 0; transition: opacity 420ms ease;
        }
        .sp-panel:hover::after, .sp-panel:focus-visible::after { opacity: 1; }

        .sp-title {
          margin: 0; font-family: var(--font-serif); font-weight: 600;
          font-size: clamp(2.7rem, 14.6cqw, 7.2rem); line-height: 0.9; letter-spacing: -0.05em;
        }
        .sp-title-solo {
          font-size: clamp(1.35rem, 4.4vw, 4.4rem); line-height: 1; white-space: nowrap;
          letter-spacing: -0.045em;
        }
        /* Tre righe con "AZIENDA / SOCIETÀ": il font scende con la larghezza del pannello. */
        .sp-title-wide { font-size: clamp(1.3rem, 10.6cqw, 5rem); }
        .sp-title-wide span { display: block; white-space: nowrap; }
        .sp-title-solo-wide { font-size: clamp(1.05rem, 4vw, 4.2rem); }
        .sp-lede {
          margin: 1.2rem 0 0; max-width: 46ch; font-size: clamp(0.85rem, 1.3vw, 1rem);
          line-height: 1.6; opacity: 0.85; animation: sp-fade-up 720ms cubic-bezier(0.22, 0.61, 0.36, 1) both;
        }
        .sp-enter {
          display: inline-flex; align-items: center; gap: 0.5rem; margin-top: 1.6rem;
          font-size: 0.72rem; font-weight: 700; letter-spacing: 0.18em; text-transform: uppercase;
          opacity: 0.72; transition: opacity 260ms ease;
        }
        .sp-panel:hover .sp-enter { opacity: 1; }

        .sp-page { background: var(--paper); }
        .sp-nav {
          position: sticky; top: 0; z-index: 30;
          display: flex; flex-wrap: wrap; align-items: center; gap: 0.6rem 1.4rem;
          width: min(1180px, calc(100% - 3rem)); margin: 0 auto; padding: 0.95rem 0;
          border-bottom: 1px solid var(--line); background: var(--paper);
        }
        .sp-brand { font-size: 1.05rem; font-weight: 700; letter-spacing: -0.02em; }
        .sp-brand b { font-weight: 700; color: var(--ink-soft); }
        .sp-nav-links { display: flex; flex: 1; flex-wrap: wrap; gap: 0.4rem 1.2rem; margin: 0; padding: 0; list-style: none; font-size: 0.84rem; font-weight: 600; }
        .sp-nav-links a { color: var(--ink-soft); }
        .sp-nav-links a:hover { color: var(--ink); }
        .sp-nav-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 0.5rem; }
        .sp-ghost {
          display: inline-flex; align-items: center; gap: 0.35rem;
          border: 1px solid var(--line); border-radius: 999px; padding: 0.42rem 0.8rem;
          background: transparent; color: var(--ink-soft); font-size: 0.76rem; font-weight: 600;
        }
        .sp-ghost:hover { border-color: var(--line-strong); color: var(--ink); }

        .sp-section { width: min(1180px, calc(100% - 3rem)); margin: 0 auto; padding: clamp(3rem, 6vw, 4.75rem) 0; scroll-margin-top: 5rem; }
        .sp-section-band { border-top: 1px solid var(--line); }
        .sp-section h2 { max-width: 22ch; }
        .sp-sub { max-width: 58ch; font-size: 0.92rem; color: var(--ink-soft); }

        .sp-reasons { display: grid; gap: 1.1rem; margin-top: 2rem; grid-template-columns: repeat(3, minmax(0, 1fr)); }
        .sp-reason { border-top: 2px solid var(--forest); padding-top: 1rem; }
        .sp-icon {
          display: inline-flex; align-items: center; justify-content: center;
          width: 2.6rem; height: 2.6rem; border-radius: 999px;
          background: var(--blue-soft); color: var(--forest);
        }
        .sp-reason h3 { margin: 0.9rem 0 0.35rem; font-size: 1rem; }
        .sp-reason p { margin: 0; font-size: 0.85rem; line-height: 1.55; color: var(--ink-soft); }

        .sp-plan-grid { display: grid; gap: 0.9rem; margin-top: 1.6rem; grid-template-columns: repeat(4, minmax(0, 1fr)); }
        .sp-plan { display: flex; flex-direction: column; padding: 1.1rem 1.1rem 1.2rem; border: 1px solid var(--line); border-radius: 14px; background: var(--surface); }
        .sp-plan-featured { border-color: var(--forest); background: var(--forest); color: var(--surface); }
        .sp-plan-head { display: flex; align-items: center; justify-content: space-between; gap: 0.5rem; }
        .sp-plan-head h3 { margin: 0; font-family: var(--font-sans); font-size: 0.72rem; font-weight: 700; letter-spacing: 0.13em; text-transform: uppercase; }
        .sp-badge { border-radius: 999px; padding: 0.14rem 0.5rem; background: var(--lime); color: var(--forest); font-size: 0.55rem; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; }
        .sp-price { margin: 0.7rem 0 0; font-family: var(--font-serif); font-size: 1.9rem; font-weight: 600; letter-spacing: -0.035em; line-height: 1; font-variant-numeric: tabular-nums; }
        .sp-cadence { margin: 0.35rem 0 0.9rem; font-size: 0.7rem; opacity: 0.75; }
        .sp-limits { display: grid; margin: 0; padding: 0; }
        .sp-limits div { display: flex; align-items: baseline; justify-content: space-between; gap: 0.6rem; padding: 0.4rem 0; border-top: 1px solid var(--line); font-size: 0.75rem; }
        .sp-plan-featured .sp-limits div { border-color: rgba(255, 255, 255, 0.16); }
        .sp-limits dt { color: var(--ink-soft); }
        .sp-plan-featured .sp-limits dt { color: var(--on-dark-soft); }
        .sp-limits dd { margin: 0; font-weight: 650; text-align: right; font-variant-numeric: tabular-nums; }
        .sp-more { display: inline-flex; align-items: center; gap: 0.4rem; margin-top: 1.4rem; font-size: 0.85rem; }

        .sp-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 0.75rem; margin-top: 1.5rem; }

        .sp-footer {
          display: flex; flex-wrap: wrap; align-items: flex-start; justify-content: space-between; gap: 1.5rem;
          width: min(1180px, calc(100% - 3rem)); margin: 0 auto; padding: 2rem 0 2.5rem;
          border-top: 1px solid var(--line);
        }
        .sp-foot-links { display: flex; flex-wrap: wrap; gap: 0.4rem 1.4rem; margin: 0; padding: 0; list-style: none; font-size: 0.8rem; color: var(--ink-soft); }

        .sp-fade-in { animation: sp-fade-in 640ms cubic-bezier(0.22, 0.61, 0.36, 1) both; }
        .sp-fade-up { animation: sp-fade-up 720ms cubic-bezier(0.22, 0.61, 0.36, 1) both; }
        @keyframes sp-fade-in { from { opacity: 0; transform: translateY(-8px); } to { opacity: 1; transform: none; } }
        @keyframes sp-fade-up { from { opacity: 0; transform: translateY(14px); } to { opacity: 1; transform: none; } }

        @media (max-width: 980px) {
          .sp-reasons { grid-template-columns: 1fr; }
          .sp-plan-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        }

        /* Mobile: due fasce piene, una sopra l'altra. Niente hover che sposta. */
        @media (max-width: 760px) {
          .sp-hero { flex-direction: column; }
          .sp-panel { flex-grow: 0 !important; min-height: 50dvh; padding: 2rem 1.4rem; }
          .sp-panel-gone { display: none; }
          .sp-panel-full { min-height: 100dvh; }
          .sp-mark-auto { color: var(--forest); }
          .sp-title { font-size: clamp(2.4rem, 10.6vw, 4rem); }
          .sp-title-wide { font-size: clamp(1.25rem, 9.4vw, 3rem); }
          .sp-title-solo { font-size: clamp(1.15rem, 6.2vw, 2rem); }
          .sp-title-solo-wide { font-size: clamp(0.95rem, 4.3vw, 1.6rem); }
          .sp-plan-grid { grid-template-columns: 1fr; }
        }

        @media (prefers-reduced-motion: reduce) {
          .sp-panel, .sp-fade-in, .sp-fade-up, .sp-lede { transition: none; animation: none; }
        }
      `}</style>
    </div>
  );
}
