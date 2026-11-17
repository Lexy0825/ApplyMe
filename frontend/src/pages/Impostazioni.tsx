import { useState } from "react";
import { Link } from "react-router-dom";
import { Badge } from "../components/Badge";
import { Button, buttonClass } from "../components/Button";
import { Field, TextInput } from "../components/Field";
import { Note } from "../components/Note";
import { PageHeader } from "../components/PageHeader";
import { savedFilters, sourceOptions } from "../mocks/data";
import { cn } from "../lib/cn";
import { resetTour, TOUR_RESTART_EVENT } from "../lib/visitor";
import type { SourceOption } from "../types";

function Switch({
  checked,
  onChange,
  label,
}: {
  checked: boolean;
  onChange: () => void;
  label: string;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      onClick={onChange}
      className={cn(
        "relative inline-flex h-6 w-11 shrink-0 items-center rounded-full border transition-colors",
        checked ? "border-ink bg-ink" : "border-rule-strong bg-rule/50",
      )}
    >
      <span
        aria-hidden
        className={cn(
          "block size-4 rounded-full bg-surface transition-transform",
          checked ? "translate-x-[22px]" : "translate-x-1",
        )}
      />
    </button>
  );
}

export default function Impostazioni() {
  const [sources, setSources] = useState<SourceOption[]>(sourceOptions);
  const [dailyLimit, setDailyLimit] = useState("25");
  const [perSourceLimit, setPerSourceLimit] = useState("15");
  const [saved, setSaved] = useState(false);

  function toggleSource(id: string) {
    setSources((current) =>
      current.map((source) => (source.id === id ? { ...source, enabled: !source.enabled } : source)),
    );
    setSaved(false);
  }

  return (
    <>
      <div data-tour="settings">
        <PageHeader
          title="Impostazioni"
          description="Personalizza le fonti e le ricerche."
        />
      </div>

      <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_320px]">
        <div className="space-y-10">
          <section aria-labelledby="sources-title">
            <h2 id="sources-title" className="text-[20px]">
              Fonti
            </h2>
            <p className="mt-2 max-w-[62ch] text-sm leading-relaxed text-ink-soft">
              Attiva le fonti che vuoi includere nelle ricerche.
            </p>

            <ul className="mt-5 divide-y divide-rule border-y border-rule">
              {sources.map((source) => (
                <li key={source.id} className="flex flex-wrap items-start justify-between gap-4 py-4">
                  <div className="max-w-[52ch]">
                    <div className="flex items-center gap-2">
                      <p className="text-sm font-medium">{source.name}</p>
                      {source.enabled ? <Badge tone="verified">Attiva</Badge> : <Badge>Disattivata</Badge>}
                    </div>
                    <p className="mt-1 text-[13px] leading-relaxed text-ink-soft">
                      {source.description}
                    </p>
                    <p className="mt-1 text-[12px] leading-relaxed text-ink-soft">{source.note}</p>
                  </div>
                  <Switch
                    checked={source.enabled}
                    onChange={() => toggleSource(source.id)}
                    label={`Attiva ${source.name}`}
                  />
                </li>
              ))}
            </ul>
          </section>

          <section aria-labelledby="limits-title" className="border-t border-rule pt-8">
            <h2 id="limits-title" className="text-[20px]">
              Limiti di ricerca
            </h2>
            <p className="mt-2 max-w-[62ch] text-sm leading-relaxed text-ink-soft">
              Imposta il numero massimo di ricerche.
            </p>

            <div className="mt-5 grid gap-4 sm:grid-cols-2">
              <Field
                label="Ricerche al giorno"
                htmlFor="daily-limit"
                hint="Totale su tutte le fonti attive."
              >
                <TextInput
                  id="daily-limit"
                  type="number"
                  min={1}
                  max={100}
                  value={dailyLimit}
                  onChange={(event) => {
                    setDailyLimit(event.target.value);
                    setSaved(false);
                  }}
                />
              </Field>
              <Field
                label="Ricerche per fonte"
                htmlFor="source-limit"
                hint="Vale per LinkedIn e Indeed separatamente."
              >
                <TextInput
                  id="source-limit"
                  type="number"
                  min={1}
                  max={50}
                  value={perSourceLimit}
                  onChange={(event) => {
                    setPerSourceLimit(event.target.value);
                    setSaved(false);
                  }}
                />
              </Field>
            </div>
          </section>

          <section aria-labelledby="filters-title" className="border-t border-rule pt-8">
            <h2 id="filters-title" className="text-[20px]">
              Filtri salvati
            </h2>
            <ul className="mt-4 divide-y divide-rule border-y border-rule">
              {savedFilters.map((filter) => (
                <li key={filter.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                  <div>
                    <p className="text-[13px] font-medium">{filter.label}</p>
                    <p className="text-[12px] text-ink-soft">
                      {filter.filters.query} · {filter.filters.location}
                      {filter.filters.remoteOnly ? " · solo remoto" : ""}
                    </p>
                  </div>
                  <Link
                    to={`/ricerca?q=${encodeURIComponent(filter.filters.query)}`}
                    className="text-[13px] underline decoration-rule-strong underline-offset-4 hover:decoration-ink"
                  >
                    Apri nella ricerca
                  </Link>
                </li>
              ))}
            </ul>
          </section>

          <section aria-labelledby="data-title" className="border-t border-rule pt-8">
            <h2 id="data-title" className="text-[20px]">
              Affinità e dati personali
            </h2>
            <div className="mt-4 space-y-4 text-sm leading-relaxed text-ink-soft">
              <p className="max-w-[68ch]">
                L'affinità è calcolata dal ranking sui dati del profilo e non usa stipendi stimati.
                Nell'annuncio mostriamo solo la retribuzione dichiarata dalla fonte.
              </p>
              <p className="max-w-[68ch]">
                Il CV, i link e le lettere restano modificabili dal tuo profilo.
              </p>
            </div>
          </section>

          <section aria-labelledby="tour-title" className="border-t border-rule pt-8">
            <h2 id="tour-title" className="text-[20px]">
              Tutorial
            </h2>
            <p className="mt-2 max-w-[62ch] text-sm leading-relaxed text-ink-soft">
              Rivedi il percorso guidato su profilo, ricerca, CV e candidature. Puoi saltarlo in
              qualsiasi momento; non viene mostrato di nuovo da solo.
            </p>
            <Button
              variant="secondary"
              className="mt-4"
              onClick={() => {
                resetTour("app");
                window.dispatchEvent(new Event(TOUR_RESTART_EVENT));
              }}
            >
              Rivedi il tutorial
            </Button>
          </section>

          <div className="flex flex-wrap items-center gap-3 border-t border-rule pt-6">
            <Button onClick={() => setSaved(true)}>Salva impostazioni</Button>
            <p className="text-[12px] text-ink-soft">
              Le preferenze restano attive durante questa sessione.
            </p>
          </div>

          {saved ? (
            <Note tone="success" title="Preferenze aggiornate">
              Fonti e limiti restano attivi durante questa sessione.
            </Note>
          ) : null}
        </div>

        <aside className="space-y-6 lg:border-l lg:border-rule lg:pl-8">
          <div>
            <h2 className="font-sans text-[13px] font-semibold">Stato delle fonti</h2>
            <ul className="mt-3 space-y-2 text-[13px]">
              {sources.map((source) => (
                <li key={source.id} className="flex items-center justify-between gap-2">
                  <span>{source.name}</span>
                  <Badge tone={source.enabled ? "verified" : "neutral"}>
                    {source.enabled ? "Attiva" : "Spenta"}
                  </Badge>
                </li>
              ))}
            </ul>
          </div>

          <div className="border-t border-rule pt-5">
            <h2 className="font-sans text-[13px] font-semibold">Cosa non facciamo</h2>
            <ul className="mt-3 space-y-2 text-[12px] leading-relaxed text-ink-soft">
              <li>Nessun login automatico o bypass di CAPTCHA.</li>
              <li>Nessuna candidatura inviata al posto tuo.</li>
              <li>La candidatura parte dalla pagina Lettera solo dopo l'approvazione di CV e lettera; richiede SMTP configurato.</li>
            </ul>
          </div>

          <div className="border-t border-rule pt-5">
            <Link to="/cv" className={buttonClass({ variant: "secondary", size: "sm", className: "w-full" })}>
              Gestisci CV e versioni
            </Link>
          </div>
        </aside>
      </div>
    </>
  );
}
