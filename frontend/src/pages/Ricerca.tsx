import { useEffect, useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Button } from "../components/Button";
import { UsageBlockedNote, UsageHint, usageAllows } from "../components/UsageMeter";
import { EmptyState } from "../components/EmptyState";
import { Field, TextInput, inputClass } from "../components/Field";
import { JobRow } from "../components/JobRow";
import { Note } from "../components/Note";
import { PageHeader } from "../components/PageHeader";
import { RateLimitNote } from "../components/RateLimitNote";
import { SkeletonRows } from "../components/Skeleton";
import { api } from "../lib/api";
import { isRateLimitMessage } from "../lib/errors";
import { estimateNetMonthly, formatEuro } from "../lib/salary";
import { useAppState } from "../lib/appState";
import useAsync from "../lib/useAsync";
import type { UsageResponse } from "../lib/usage";
import type {
  ApiResult,
  Job,
  JobSource,
  JobTypeFilter,
  SearchFilters,
  SearchFiltersProposal,
  SeniorityFilter,
  WorkMode,
} from "../types";

const locations = ["Tutte", "Milano", "Torino", "Bologna", "Remoto"];
const sources: JobSource[] = [
  "Adzuna",
  "Jooble",
  "Careerjet",
  "Jobicy",
  "Remotive",
  "inPA",
];
const jobTypes: JobTypeFilter[] = [
  "full-time",
  "part-time",
  "contract",
  "internship",
  "temporary",
];
const ALL_WORK_MODES: WorkMode[] = ["remote", "hybrid", "on-site"];
const workModeLabels: Record<WorkMode, string> = {
  remote: "Da remoto",
  hybrid: "Ibrido",
  "on-site": "In sede",
};
const seniorityLabels: Record<Exclude<SeniorityFilter, "">, string> = {
  internship: "Stage / internship",
  junior: "Junior",
  mid: "Mid-level",
  senior: "Senior",
  lead: "Lead / principal",
};

function emptyFilters(query = ""): SearchFilters {
  return {
    query,
    sources: [...sources],
    location: "Tutte",
    remoteOnly: false,
    salaryCurrency: "EUR",
    seniority: "",
    jobTypes: [],
    postedWithinDays: 30,
    excludeCompanies: [],
    excludeKeywords: [],
    skills: [],
    workModes: [...ALL_WORK_MODES],
  };
}

function toggleValue<T>(values: T[], value: T): T[] {
  return values.includes(value)
    ? values.filter((item) => item !== value)
    : [...values, value];
}

function FilterChip({
  active,
  onClick,
  inactive = false,
  children,
}: {
  active: boolean;
  onClick: () => void;
  inactive?: boolean;
  children: string;
}) {
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={onClick}
      title={inactive ? `${children} non è configurata: la ricerca la salta.` : undefined}
      className={
        active
          ? "rounded-full border border-pop bg-pop px-3 py-1.5 text-[12px] font-medium text-white"
          : "rounded-full border border-rule-strong bg-surface px-3 py-1.5 text-[12px] text-ink-soft hover:border-pop"
      }
    >
      {children}
      {inactive ? (
        <span className="ml-1.5 text-[10px] uppercase tracking-wide opacity-70">
          non attiva
        </span>
      ) : null}
    </button>
  );
}

function listFromInput(value: string): string[] {
  return value
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

function listToInput(values: string[] | undefined): string {
  return (values ?? []).join(", ");
}

function withProposal(
  proposal: SearchFiltersProposal,
  queryFallback: string,
  urlQuery = "",
): SearchFilters {
  const proposed = proposal.filters;
  return {
    ...emptyFilters(urlQuery || queryFallback),
    ...proposed,
    query: urlQuery || proposed.query || queryFallback,
    sources: proposed.sources?.length ? proposed.sources : [...sources],
    location: proposed.location || "Tutte",
    workModes:
      proposed.workModes && proposed.workModes.length > 0
        ? proposed.workModes
        : [...ALL_WORK_MODES],
  };
}

export default function Ricerca() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const initialQuery = searchParams.get("q") ?? "";
  const [form, setForm] = useState<SearchFilters>(emptyFilters(initialQuery));
  const [applied, setApplied] = useState<SearchFilters>(form);
  const [proposal, setProposal] = useState<SearchFiltersProposal | null>(null);
  const [prefsReady, setPrefsReady] = useState(false);
  const [saving, setSaving] = useState(false);
  const [regenerating, setRegenerating] = useState(false);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [liveSources, setLiveSources] = useState<JobSource[] | null>(null);
  const [manualUrl, setManualUrl] = useState("");
  const [manualTitle, setManualTitle] = useState("");
  const [manualCompany, setManualCompany] = useState("");
  const [manualText, setManualText] = useState("");
  const [manualBusy, setManualBusy] = useState(false);
  const [manualError, setManualError] = useState<string | null>(null);
  const { savedJobIds, toggleSaved } = useAppState();

  // Catalogo delle fonti attive: le fonti spente o di sola fixture non devono
  // comparire fra i filtri dell'utente.
  useEffect(() => {
    let active = true;
    api
      .listLiveSources()
      .then((list) => {
        if (active && list.length > 0) setLiveSources(list);
      })
      .catch(() => {
        // Senza catalogo restano i default: la ricerca li riporta comunque.
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    let active = true;
    api
      .getSearchFilters()
      .then((outcome) => {
        if (!active) return;
        setProposal(outcome);
        const next = withProposal(outcome, initialQuery);
        setForm(next);
        setApplied(next);
      })
      .catch(() => {
        // A user without a profile can still search with the neutral defaults.
      })
      .finally(() => {
        if (active) setPrefsReady(true);
      });
    return () => {
      active = false;
    };
    // The initial URL query is the only external input for this first load.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const { data: usage } = useAsync<UsageResponse | null>("usage:search", async () => {
    try {
      return await api.getUsage();
    } catch {
      return null;
    }
  });
  const searchAllowed = usageAllows(usage, "search");
  const { data: result, loading, error } = useAsync<ApiResult<Job[]>>(
    prefsReady ? `jobs:${JSON.stringify(applied)}` : "jobs:waiting",
    () =>
      prefsReady
        ? api.listJobs(applied)
        : Promise.resolve({ data: [], source: "api" } as ApiResult<Job[]>),
  );
  const jobs = result?.data ?? [];
  const inactiveSources = result?.inactiveSources ?? [];
  // Le fonti spente o non configurate non occupano spazio nella UI: restano
  // selezionabili solo quelle che hanno davvero girato.
  const visibleSources = (liveSources ?? sources).filter(
    (source) => !inactiveSources.includes(source),
  );
  const rateLimited = isRateLimitMessage(error);
  const salaryMin = form.salaryMin && form.salaryMin > 0 ? form.salaryMin : null;
  const netEstimate = estimateNetMonthly(salaryMin ?? 55_000);

  function markEdited() {
    setSaveMessage(null);
    setSaveError(null);
  }

  function update<K extends keyof SearchFilters>(key: K, value: SearchFilters[K]) {
    setForm((current) => ({ ...current, [key]: value }));
    markEdited();
  }

  function toggleSource(source: JobSource) {
    setForm((current) => ({ ...current, sources: toggleValue(current.sources, source) }));
    markEdited();
  }

  function toggleWorkMode(mode: WorkMode) {
    setForm((current) => {
      const workModes = toggleValue(current.workModes ?? [], mode);
      return {
        ...current,
        workModes,
        remoteOnly: workModes.length === 1 && workModes[0] === "remote",
      };
    });
    markEdited();
  }

  function toggleJobType(jobType: JobTypeFilter) {
    update("jobTypes", toggleValue(form.jobTypes ?? [], jobType));
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setApplied({ ...form, sources: [...form.sources] });
  }

  function resetFilters() {
    const empty = emptyFilters(initialQuery);
    setForm(empty);
    setApplied(empty);
    setProposal(null);
    setSaveMessage(null);
    setSaveError(null);
  }

  /**
   * Toglie i filtri che vengono dal profilo (località, seniority, stipendio,
   * competenze, contratto, data, esclusioni) e rilancia subito la ricerca.
   * Le parole chiave restano: sono l'intenzione dell'utente, non un filtro
   * dedotto.
   */
  function widenFilters(queryOverride?: string) {
    const widened: SearchFilters = {
      ...form,
      location: "Tutte",
      salaryMin: undefined,
      seniority: "",
      skills: [],
      jobTypes: [],
      postedWithinDays: undefined,
      company: undefined,
      excludeCompanies: [],
      excludeKeywords: [],
      workModes: [...ALL_WORK_MODES],
      remoteOnly: false,
    };
    const next = queryOverride ? { ...widened, query: queryOverride } : widened;
    setForm(next);
    setApplied(next);
  }

  async function saveFilters() {
    setSaving(true);
    setSaveError(null);
    setSaveMessage(null);
    try {
      const outcome = await api.saveSearchFilters(form);
      setProposal(outcome);
      setSaveMessage("Filtri salvati nel profilo. Li ritroverai alla prossima ricerca.");
    } catch (cause) {
      setSaveError(cause instanceof Error ? cause.message : "Salvataggio non riuscito.");
    } finally {
      setSaving(false);
    }
  }

  async function regenerateFilters() {
    setRegenerating(true);
    setSaveError(null);
    setSaveMessage(null);
    try {
      const outcome = await api.regenerateSearchFilters();
      const next = withProposal(outcome, form.query, initialQuery);
      setProposal(outcome);
      setForm(next);
      setApplied(next);
      setSaveMessage("Filtri rigenerati dal CV. Puoi modificarli prima di cercare.");
    } catch (cause) {
      setSaveError(cause instanceof Error ? cause.message : "Rigenerazione non riuscita.");
    } finally {
      setRegenerating(false);
    }
  }

  /**
   * Annuncio già trovato dall'utente: il backend legge il link (o il testo
   * incollato) e lo registra, poi si apre il dettaglio da cui parte
   * l'adattamento del CV, che consuma i crediti AI.
   */
  async function importManualJob(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setManualError(null);
    if (!manualUrl.trim() && !manualText.trim()) {
      setManualError("Incolla il link dell'annuncio oppure il suo testo.");
      return;
    }
    setManualBusy(true);
    try {
      const job = await api.addManualJob({
        url: manualUrl,
        title: manualTitle,
        company: manualCompany,
        description: manualText,
      });
      navigate(`/annunci/${job.id}`);
    } catch (cause) {
      setManualError(
        cause instanceof Error ? cause.message : "Non è stato possibile aggiungere l'annuncio.",
      );
    } finally {
      setManualBusy(false);
    }
  }

  const resultCount = jobs.length;
  const impact = result?.filterImpact;
  const counts = impact?.byFilter ?? {};
  const locationFilter = applied.location !== "Tutte" ? applied.location : null;
  // I filtri che vengono dal profilo e che la ricerca sta usando adesso, con il
  // numero di annunci che ciascuno ha escluso quando il backend lo sa.
  const activeProfileFilters = [
    locationFilter ? { key: "location", label: `Località: ${locationFilter}` } : null,
    applied.seniority
      ? { key: "seniority", label: `Seniority: ${seniorityLabels[applied.seniority]}` }
      : null,
    applied.salaryMin
      ? { key: "salary", label: `Retribuzione: ${formatEuro(applied.salaryMin)}` }
      : null,
    applied.skills && applied.skills.length > 0
      ? { key: "skills", label: `Competenze: ${applied.skills.join(", ")}` }
      : null,
    applied.jobTypes && applied.jobTypes.length > 0
      ? { key: "job_types", label: `Contratto: ${applied.jobTypes.join(", ")}` }
      : null,
    applied.postedWithinDays
      ? { key: "posted", label: `Pubblicati da ${applied.postedWithinDays} giorni` }
      : null,
    applied.company ? { key: "company", label: `Azienda: ${applied.company}` } : null,
    applied.excludeCompanies && applied.excludeCompanies.length > 0
      ? { key: "exclude_companies", label: `Escluse: ${applied.excludeCompanies.join(", ")}` }
      : null,
    applied.excludeKeywords && applied.excludeKeywords.length > 0
      ? { key: "exclude_keywords", label: `Parole escluse: ${applied.excludeKeywords.join(", ")}` }
      : null,
  ].filter((item): item is { key: string; label: string } => item !== null);
  // Le parole chiave non sono un filtro del profilo, ma se sono loro a
  // scartare tutto va detto: è il caso di "Product Designer" su fonti remote.
  const shownFilters =
    counts.keywords && applied.query
      ? [...activeProfileFilters, { key: "keywords", label: `Parole chiave: «${applied.query}»` }]
      : activeProfileFilters;
  const suggestion = impact?.keywordSuggestion ?? null;

  /**
   * Riprova con la parola suggerita dal backend, allargando anche i filtri:
   * se la frase non trova nulla e i filtri scartano tutto, cambiare solo la
   * parola lascerebbe l'utente di nuovo a zero.
   */
  function retryWithBroaderKeywords() {
    if (!suggestion) return;
    widenFilters(suggestion.keyword);
  }

  return (
    <>
      <PageHeader
        title="Ricerca annunci"
        description="Trova ruoli in linea con il tuo CV, con filtri che puoi modificare."
      />

      <section
        aria-labelledby="annuncio-trovato"
        className="mt-6 rounded-2xl border border-rule bg-surface p-4 sm:p-6"
      >
        <h2 id="annuncio-trovato" className="text-[15px] font-medium">
          Hai già trovato un annuncio?
        </h2>
        <p className="mt-1.5 max-w-2xl text-[12px] leading-relaxed text-ink-soft">
          Incolla il link dell'annuncio: lo apriamo, ne leggiamo il testo e lo prepariamo per
          l'adattamento di CV, esperienze e lettera. I crediti AI si usano quando generi la
          proposta, non per aggiungere il link.
        </p>
        <form onSubmit={importManualJob} className="mt-4 space-y-4">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:gap-4">
            <div className="min-w-0 sm:flex-1">
              <Field
                label="Link dell'annuncio"
                htmlFor="manual-url"
                hint="LinkedIn, sito dell'azienda, bacheca o portale."
              >
                <TextInput
                  id="manual-url"
                  type="url"
                  value={manualUrl}
                  onChange={(event) => setManualUrl(event.target.value)}
                  placeholder="https://…"
                />
              </Field>
            </div>
            <Button
              type="submit"
              disabled={manualBusy}
              className="w-full sm:w-auto"
              data-testid="manual-job-submit"
            >
              {manualBusy ? "Apro l'annuncio…" : "Apri e adatta"}
            </Button>
          </div>
          <details className="text-[12px] text-ink-soft">
            <summary className="cursor-pointer select-none py-1">
              La pagina non è leggibile? Incolla il testo dell'annuncio
            </summary>
            <div className="mt-3 space-y-3">
              <div className="grid gap-3 md:grid-cols-2">
                <Field label="Titolo" htmlFor="manual-title" hint="Facoltativo se il link funziona.">
                  <TextInput
                    id="manual-title"
                    value={manualTitle}
                    onChange={(event) => setManualTitle(event.target.value)}
                    placeholder="es. Senior Backend Engineer"
                  />
                </Field>
                <Field label="Azienda" htmlFor="manual-company" hint="Facoltativa.">
                  <TextInput
                    id="manual-company"
                    value={manualCompany}
                    onChange={(event) => setManualCompany(event.target.value)}
                    placeholder="es. Northwind Data"
                  />
                </Field>
              </div>
              <Field
                label="Testo dell'annuncio"
                htmlFor="manual-text"
                hint="Incolla la descrizione: è quello che l'agente legge per adattare il CV."
              >
                <textarea
                  id="manual-text"
                  rows={5}
                  value={manualText}
                  onChange={(event) => setManualText(event.target.value)}
                  className={inputClass}
                  placeholder="Incolla qui il testo dell'annuncio…"
                />
              </Field>
            </div>
          </details>
        </form>
        {manualError ? (
          <div className="mt-3">
            <Note tone="error" title="Annuncio non aggiunto">
              {manualError}
            </Note>
          </div>
        ) : null}
      </section>

      <div className="mt-4 flex flex-wrap items-center justify-between gap-3 py-3">
        <div className="text-[12px] text-ink-soft">
          {!prefsReady ? (
            "Carico i filtri proposti dal profilo…"
          ) : proposal?.generated ? (
            <>
              <strong className="font-semibold text-ink">Proposta dal CV.</strong>{" "}
              {proposal.reason}
            </>
          ) : proposal ? (
            <>
              <strong className="font-semibold text-ink">Filtri del profilo.</strong>{" "}
              Puoi modificarli e salvarli di nuovo.
            </>
          ) : (
            "Filtri manuali. Carica un CV nel profilo per ricevere una proposta automatica."
          )}
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={() => void regenerateFilters()}
            disabled={regenerating || saving}
          >
            {regenerating ? "Rigenero…" : "Rigenera dal CV"}
          </Button>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={() => void saveFilters()}
            disabled={saving || regenerating}
          >
            {saving ? "Salvo…" : "Salva filtri"}
          </Button>
        </div>
      </div>

      {saveMessage ? (
        <div className="mt-3">
          <Note tone="success" title="Filtri aggiornati">
            {saveMessage}
          </Note>
        </div>
      ) : null}
      {saveError ? (
        <div className="mt-3">
          <Note tone="error" title="Filtri non salvati">
            {saveError}
          </Note>
        </div>
      ) : null}

      <form
        onSubmit={handleSubmit}
        data-tour="search-filters"
        className="space-y-6 py-5"
      >
        <div className="grid gap-4 lg:grid-cols-3">
          <Field label="Parole chiave" htmlFor="keywords" hint="Ruolo, competenza o titolo.">
            <input
              id="keywords"
              type="search"
              value={form.query}
              onChange={(event) => update("query", event.target.value)}
              placeholder="product designer, design system…"
              className={inputClass}
            />
          </Field>
          <Field label="Località" htmlFor="location" hint="Lascia “Tutte” per qualsiasi sede.">
            <>
              <input
                id="location"
                list="location-options"
                value={form.location}
                onChange={(event) => update("location", event.target.value)}
                className={inputClass}
                placeholder="Tutte, Milano, Remoto…"
              />
              <datalist id="location-options">
                {locations.map((location) => (
                  <option key={location} value={location} />
                ))}
              </datalist>
            </>
          </Field>
          <Field label="Azienda" htmlFor="company" hint="Filtra per nome dell’azienda.">
            <TextInput
              id="company"
              value={form.company ?? ""}
              onChange={(event) => update("company", event.target.value)}
              placeholder="es. Aurora Labs"
            />
          </Field>
        </div>

        <section aria-labelledby="work-mode-title">
          <p id="work-mode-title" className="text-[12px] font-medium text-ink-soft">
            Modalità di lavoro
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            {(Object.keys(workModeLabels) as WorkMode[]).map((mode) => (
              <FilterChip
                key={mode}
                active={(form.workModes ?? []).includes(mode)}
                onClick={() => toggleWorkMode(mode)}
              >
                {workModeLabels[mode]}
              </FilterChip>
            ))}
          </div>
        </section>

        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          <div data-tour="salary">
          <Field
            label="Retribuzione minima"
            htmlFor="salary-min"
            hint="Annuo, in euro. Gli annunci senza stipendio restano visibili."
            footer={
              netEstimate ? (
                <p className="text-[12px] leading-snug text-ink-soft">
                  {salaryMin ? "Stima netta: " : "Es. 55.000 € lordi → "}
                  <strong className="font-semibold text-ink">
                    ≈ {formatEuro(netEstimate.monthly)} {salaryMin ? "al mese" : "netti al mese"}
                  </strong>{" "}
                  su 13 mensilità · circa {Math.round(netEstimate.taxRate * 100)}% tra contributi e
                  imposte.
                </p>
              ) : null
            }
          >
            <TextInput
              id="salary-min"
              type="number"
              min={0}
              step={1000}
              value={form.salaryMin ?? ""}
              onChange={(event) =>
                update(
                  "salaryMin",
                  event.target.value ? Number(event.target.value) : undefined,
                )
              }
              placeholder="es. 45000"
            />
          </Field>
          </div>
          <Field label="Seniority" htmlFor="seniority" hint="Filtro indicativo dal titolo.">
            <select
              id="seniority"
              value={form.seniority ?? ""}
              onChange={(event) => update("seniority", event.target.value as SeniorityFilter)}
              className={inputClass}
            >
              <option value="">Qualsiasi</option>
              {(Object.keys(seniorityLabels) as Exclude<SeniorityFilter, "">[]).map((value) => (
                <option key={value} value={value}>
                  {seniorityLabels[value]}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Pubblicato da" htmlFor="posted" hint="Gli annunci senza data restano visibili.">
            <select
              id="posted"
              value={form.postedWithinDays ?? ""}
              onChange={(event) =>
                update(
                  "postedWithinDays",
                  event.target.value ? Number(event.target.value) : undefined,
                )
              }
              className={inputClass}
            >
              <option value="">Qualsiasi data</option>
              <option value="7">Ultimi 7 giorni</option>
              <option value="14">Ultimi 14 giorni</option>
              <option value="30">Ultimi 30 giorni</option>
              <option value="90">Ultimi 90 giorni</option>
            </select>
          </Field>
          <Field label="Limite risultati" htmlFor="limit" hint="Il backend restituisce al massimo 100 annunci.">
            <input id="limit" value="25 per ricerca" readOnly className={inputClass} />
          </Field>
        </div>

        <section aria-labelledby="job-type-title">
          <p id="job-type-title" className="text-[12px] font-medium text-ink-soft">
            Tipo di contratto
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            {jobTypes.map((jobType) => (
              <FilterChip
                key={jobType}
                active={(form.jobTypes ?? []).includes(jobType)}
                onClick={() => toggleJobType(jobType)}
              >
                {jobType}
              </FilterChip>
            ))}
          </div>
        </section>

        <div className="grid gap-4 md:grid-cols-2">
          <Field
            label="Competenze chiave"
            htmlFor="skills"
            hint="Separate da virgole; basta una competenza presente nell’annuncio."
          >
            <TextInput
              id="skills"
              value={listToInput(form.skills)}
              onChange={(event) => update("skills", listFromInput(event.target.value))}
              placeholder="es. python, sql, figma"
            />
          </Field>
          <Field
            label="Aziende da escludere"
            htmlFor="exclude-companies"
            hint="Nomi separati da virgole."
          >
            <TextInput
              id="exclude-companies"
              value={listToInput(form.excludeCompanies)}
              onChange={(event) => update("excludeCompanies", listFromInput(event.target.value))}
              placeholder="es. Agenzia X, Studio Y"
            />
          </Field>
          <Field
            label="Parole da escludere"
            htmlFor="exclude-keywords"
            hint="Separate da virgole; basta una parola nel titolo o nella descrizione."
          >
            <TextInput
              id="exclude-keywords"
              value={listToInput(form.excludeKeywords)}
              onChange={(event) => update("excludeKeywords", listFromInput(event.target.value))}
              placeholder="es. stage, notturno"
            />
          </Field>
          <div className="flex items-end">
            <p className="text-[12px] leading-relaxed text-ink-soft">
              I filtri su seniority, contratto, retribuzione e data sono applicati dal backend
              quando la fonte espone il dato; gli annunci senza informazione non vengono
              nascosti automaticamente.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 pt-2">
          <span className="text-[12px] font-medium text-ink-soft">Fonti</span>
          {visibleSources.map((source) => (
            <FilterChip
              key={source}
              active={form.sources.includes(source)}
              inactive={inactiveSources.includes(source)}
              onClick={() => toggleSource(source)}
            >
              {source}
            </FilterChip>
          ))}
          {form.sources.length === 0 ? (
            <span className="text-[12px] text-alert">Seleziona almeno una fonte.</span>
          ) : null}
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <Button
            type="submit"
            disabled={form.sources.length === 0 || !searchAllowed}
            data-testid="search-submit"
          >
            Cerca annunci
          </Button>
          <Button type="button" variant="ghost" onClick={resetFilters}>
            Azzera i filtri
          </Button>
        </div>
        <div className="mt-2 space-y-2">
          <UsageHint usage={usage} kind="search" />
          <UsageBlockedNote usage={usage} kind="search" />
        </div>
      </form>

      <div className="mt-6 flex flex-wrap items-center justify-between gap-3">
        <p className="text-[13px] text-ink-soft" aria-live="polite">
          {!prefsReady || loading
            ? "Cerco annunci…"
            : error
              ? "Ricerca non riuscita"
              : `${resultCount} ${resultCount === 1 ? "annuncio trovato" : "annunci trovati"} per questa ricerca`}
        </p>
        <div className="flex items-center gap-2">
          <span className="text-[12px] text-ink-soft">{savedJobIds.length} salvati</span>
        </div>
      </div>

      {error ? (
        <div className="mt-4 space-y-3">
          <RateLimitNote message={error} />
          {rateLimited ? null : (
            <Note tone="error" title="Accesso alla ricerca non riuscito">
              {error}
            </Note>
          )}
        </div>
      ) : null}

      {result?.notice && result.source === "api" ? (
        <div className="mt-4">
          <Note title="Avviso dalla ricerca">{result.notice}</Note>
        </div>
      ) : null}

      {loading || !prefsReady ? (
        <SkeletonRows rows={4} />
      ) : jobs.length > 0 ? (
        <div className="mt-2">
          {jobs.map((job) => (
            <JobRow
              key={job.id}
              job={job}
              saved={savedJobIds.includes(job.id)}
              onToggleSaved={toggleSaved}
            />
          ))}
        </div>
      ) : !error ? (
        <div className="mt-6 space-y-4">
          {impact ? (
            <Note
              tone={impact.dropped > 0 ? "info" : undefined}
              title={
                impact.dropped > 0
                  ? `${impact.considered} annunci dalle fonti, ${impact.dropped} scartati dai filtri`
                  : "Nessun annuncio dalle fonti"
              }
            >
              <p className="text-[13px] leading-relaxed">
                {impact.considered > 0
                  ? `Le fonti hanno restituito ${impact.considered} ${impact.considered === 1 ? "annuncio" : "annunci"}, ma i filtri attuali li hanno esclusi tutti.`
                  : `Per «${applied.query || "questa ricerca"}» le fonti attive non hanno restituito annunci. La località però viene passata alle fonti e può essere parte del problema.`}{" "}
                {shownFilters.length > 0
                  ? "Questi i filtri in gioco, con quanti annunci ha escluso ciascuno quando il dato c'è:"
                  : "Non ci sono filtri da allargare: prova parole chiave più ampie o più fonti."}
              </p>
              {suggestion ? (
                <p className="mt-2 text-[13px] leading-relaxed">
                  La frase «{applied.query}» non compare in nessun annuncio, mentre «
                  {suggestion.keyword}» compare nel titolo di {suggestion.matches}{" "}
                  {suggestion.matches === 1 ? "annuncio" : "annunci"} già scaricati. Il pulsante
                  qui sotto usa quella parola e allarga anche i filtri del profilo.
                </p>
              ) : null}
              {shownFilters.length > 0 ? (
                <ul className="mt-2 flex flex-wrap gap-2">
                  {shownFilters.map((item) => (
                    <li
                      key={item.key}
                      className="rounded-full border border-rule-strong px-2.5 py-1 text-[12px]"
                    >
                      {item.label}
                      {counts[item.key] ? (
                        <strong className="ml-1 font-medium tabular-nums">−{counts[item.key]}</strong>
                      ) : null}
                    </li>
                  ))}
                </ul>
              ) : null}
            </Note>
          ) : null}
          <EmptyState
            title="Nessun annuncio con questi filtri"
            description={
              suggestion
                ? "Riprova con la parola più ampia suggerita sopra (allarga anche i filtri) oppure allarga solo i filtri."
                : "Allarga i filtri del profilo con un clic: località, seniority, stipendio, competenze e data vengono rimossi, le parole chiave restano."
            }
            action={
              <div className="flex flex-wrap items-center justify-center gap-2">
                {suggestion ? (
                  <Button onClick={retryWithBroaderKeywords}>
                    Riprova con «{suggestion.keyword}»
                  </Button>
                ) : null}
                <Button
                  variant={suggestion ? "secondary" : "primary"}
                  onClick={() => widenFilters()}
                >
                  {suggestion ? "Allarga solo i filtri" : "Allarga i filtri e cerca"}
                </Button>
              </div>
            }
          />
        </div>
      ) : null}
    </>
  );
}
