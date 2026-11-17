import { Link } from "react-router-dom";
import { buttonClass } from "../components/Button";
import { PaletteMenu } from "../components/PalettePicker";

/** Il portale aziende è un'app separata (Vite, porta 5174). */
const BUSINESS_PORTAL_URL = (import.meta.env.VITE_BUSINESS_PORTAL_URL ?? "").replace(
  /\/$/,
  "",
);
const asset = (name: string) => `${import.meta.env.BASE_URL}${name}`;

export default function Landing() {
  return (
    <main className="relative min-h-dvh bg-paper">
      <PaletteMenu />

      {/*
        Titolo in contrasto: fascia piena su mobile, piastra al centro sopra le
        due metà da xl in su.
      */}
      <div className="relative z-10 flex justify-center bg-pop px-6 pb-12 pt-16 xl:pointer-events-none xl:absolute xl:inset-0 xl:items-center xl:bg-transparent xl:p-0">
        <div className="w-full max-w-[520px] text-center text-paper xl:pointer-events-auto xl:rounded-[26px] xl:bg-pop xl:px-10 xl:py-9 xl:shadow-[0_40px_90px_-45px_rgba(0,0,0,0.65)]">
          <p className="text-[11px] font-semibold uppercase tracking-[0.34em] text-paper/70">
            ApplyMe
          </p>
          <h1 className="mt-4 text-[clamp(38px,5.2vw,60px)] font-bold leading-[0.94] tracking-[-0.05em]">
            Il lavoro giusto,
            <span className="block">senza rumore.</span>
          </h1>
        </div>
      </div>

      <div className="landing-split grid xl:min-h-dvh">
        <section
          aria-labelledby="landing-candidati"
          data-tour="landing-candidati"
          className="landing-panel flex min-w-0 flex-col justify-between gap-8 overflow-hidden bg-paper px-6 py-12 sm:px-10 xl:px-14 xl:py-16"
        >
          <div className="max-w-[34ch] xl:max-w-[300px]">
            <p className="text-[11px] font-semibold uppercase tracking-[0.24em] text-ink-soft">
              Per chi cerca
            </p>
            <h2
              id="landing-candidati"
              className="mt-4 text-[clamp(30px,3.6vw,46px)] leading-[1.02] tracking-[-0.04em]"
            >
              Cerco lavoro
            </h2>
            <p className="mt-4 text-[15px] leading-[1.65] text-ink-soft sm:text-[16px]">
              Carica il CV una volta: ApplyMe trova gli annunci che ti somigliano e prepara ogni
              candidatura con te.
            </p>
          </div>

          <figure className="landing-photo w-full max-w-[320px] xl:w-[clamp(160px,22vh,240px)]">
            <picture>
              <source srcSet={asset("landing-candidato.webp")} type="image/webp" />
              <img
                src={asset("landing-candidato.jpg")}
                alt="Un professionista durante una call di lavoro"
                width={900}
                height={1350}
                loading="lazy"
                className="aspect-[4/5] w-full rounded-[20px] border-2 border-pop object-cover shadow-[0_24px_50px_-30px_rgba(0,0,0,0.55)]"
              />
            </picture>
          </figure>

          <div className="flex flex-wrap gap-3">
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
              Accedi
            </Link>
          </div>
        </section>

        <section
          aria-labelledby="landing-aziende"
          data-tour="landing-aziende"
          className="landing-panel on-dark flex min-w-0 flex-col justify-between gap-8 overflow-hidden bg-ink px-6 py-12 text-paper sm:px-10 xl:items-end xl:px-14 xl:py-16 xl:text-right"
        >
          <div className="max-w-[34ch] xl:max-w-[300px]">
            <p className="text-[11px] font-semibold uppercase tracking-[0.24em] text-paper/55">
              Per chi assume
            </p>
            <h2
              id="landing-aziende"
              className="mt-4 text-[clamp(30px,3.6vw,46px)] leading-[1.02] tracking-[-0.04em]"
            >
              Sono un’azienda
            </h2>
            <p className="mt-4 text-[15px] leading-[1.65] text-paper/65 sm:text-[16px]">
              Entra nell’area aziende: valuta i profili con un matching spiegato sui requisiti,
              senza accesso ai CV privati.
            </p>
          </div>

          <figure className="landing-photo w-full max-w-[320px] xl:w-[clamp(160px,22vh,240px)]">
            <picture>
              <source srcSet={asset("landing-azienda.webp")} type="image/webp" />
              <img
                src={asset("landing-azienda.jpg")}
                alt="Un team riunito intorno a un tavolo di lavoro"
                width={900}
                height={1350}
                loading="lazy"
                className="aspect-[4/5] w-full rounded-[20px] border-2 border-paper object-cover shadow-[0_24px_50px_-30px_rgba(0,0,0,0.55)]"
              />
            </picture>
          </figure>

          <div className="flex flex-wrap gap-3 xl:justify-end">
            {BUSINESS_PORTAL_URL ? (
              <a
                href={`${BUSINESS_PORTAL_URL}/accedi`}
                className={buttonClass({
                  variant: "inverse",
                  className: "h-12 px-6 text-[15px]",
                })}
              >
                Accedi come azienda
              </a>
            ) : (
              <Link
                to="/accedi?tipo=azienda"
                className={buttonClass({
                  variant: "inverse",
                  className: "h-12 px-6 text-[15px]",
                })}
              >
                Accedi come azienda
              </Link>
            )}
          </div>
        </section>
      </div>
    </main>
  );
}
