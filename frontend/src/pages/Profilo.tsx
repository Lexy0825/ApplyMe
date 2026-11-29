import { useEffect, useState, type ChangeEvent, type FormEvent } from "react";
import { FileUp, FileText, Check } from "lucide-react";
import { Link } from "react-router-dom";
import { Badge } from "../components/Badge";
import { Button, buttonClass } from "../components/Button";
import { EmptyState } from "../components/EmptyState";
import { Field, TextInput } from "../components/Field";
import { Note } from "../components/Note";
import { PageHeader } from "../components/PageHeader";
import { SkeletonBlock } from "../components/Skeleton";
import { api } from "../lib/api";
import { formatAmount, formatDate } from "../lib/format";
import { safeExternalUrl } from "../lib/safety";
import useAsync from "../lib/useAsync";
import type { ApiResult, FactSource, ProfileFact } from "../types";
import type { CvVersion } from "../types";

const sourceLabels: Record<FactSource, string> = {
  cv: "CV",
  link: "link",
  manual: "manuale",
  llm_inferred: "dedotta",
};

function FactRow({ fact }: { fact: ProfileFact }) {
  const inferred = fact.source === "llm_inferred";
  return (
    <li className="flex flex-wrap items-start justify-between gap-2 border-b border-rule py-2.5 last:border-b-0">
      <div className="min-w-0">
        <p className="text-[13px] font-medium">{fact.label}</p>
        {fact.detail ? <p className="text-[12px] text-ink-soft">{fact.detail}</p> : null}
      </div>
      <Badge
        tone={inferred ? "marker" : "verified"}
        title={
          inferred
            ? "Valore stimato dall'agente, da verificare prima di usarlo"
            : `Valore dichiarato nella fonte: ${sourceLabels[fact.source]}`
        }
      >
        {inferred
          ? `Stima${typeof fact.confidence === "number" ? ` (${Math.round(fact.confidence * 100)}%)` : ""}`
          : `Fonte ${sourceLabels[fact.source]}`}
      </Badge>
    </li>
  );
}

function FactGroup({ title, facts }: { title: string; facts: ProfileFact[] }) {
  if (facts.length === 0) return null;
  return (
    <div className="rounded-2xl border border-rule bg-surface p-5">
      <h2 className="font-sans text-[13px] font-semibold">{title}</h2>
      <ul className="mt-2">
        {facts.map((fact) => (
          <FactRow key={fact.id} fact={fact} />
        ))}
      </ul>
    </div>
  );
}

export default function Profilo() {
  const [reloadKey, setReloadKey] = useState(0);
  const { data: result, loading, error } = useAsync(`profile:${reloadKey}`, () => api.getProfile());
  const [portfolio, setPortfolio] = useState("");
  const [linkedin, setLinkedin] = useState("");
  const [saving, setSaving] = useState(false);
  const [saveResult, setSaveResult] = useState<ApiResult<boolean> | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [uploadingCv, setUploadingCv] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [parsedCv, setParsedCv] = useState<CvVersion | null>(null);

  const profile = result?.data;
  const facts = profile?.facts ?? [];
  const skills = facts.filter((fact) => fact.kind === "skill");
  const softSkills = skills.filter((fact) => fact.category === "soft");
  const technicalSkills = skills.filter((fact) => fact.category !== "soft");
  const meta = [
    profile?.location,
    profile?.yearsExperience ? `${profile.yearsExperience} anni di esperienza` : null,
  ]
    .filter(Boolean)
    .join(", ");

  useEffect(() => {
    if (!profile) return;
    setPortfolio(profile.links.find((link) => link.label.toLowerCase() === "portfolio")?.url ?? "");
    setLinkedin(profile.links.find((link) => link.label.toLowerCase() === "linkedin")?.url ?? "");
  }, [profile]);

  async function handleSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setSaveError(null);
    const links: Record<string, string> = {};
    if (portfolio.trim()) links.Portfolio = portfolio.trim();
    if (linkedin.trim()) links.LinkedIn = linkedin.trim();
    try {
      const outcome = await api.saveProfileLinks(links);
      setSaveResult(outcome);
      if (outcome.source === "api") setReloadKey((key) => key + 1);
    } catch (cause) {
      setSaveResult(null);
      setSaveError(cause instanceof Error ? cause.message : "Salvataggio non riuscito.");
    } finally {
      setSaving(false);
    }
  }

  async function handleCvUpload(event: ChangeEvent<HTMLInputElement>) {
    const file = event.currentTarget.files?.[0];
    event.currentTarget.value = "";
    if (!file) return;
    setUploadingCv(true);
    setUploadError(null);
    try {
      const version = await api.uploadAndParseCv(file);
      setParsedCv(version);
      setReloadKey((key) => key + 1);
    } catch (cause) {
      setUploadError(cause instanceof Error ? cause.message : "Non è stato possibile leggere il CV.");
    } finally {
      setUploadingCv(false);
    }
  }

  return (
    <>
      <PageHeader
        title="Profilo professionale"
        description="Gestisci i tuoi link e controlla le informazioni del profilo."
        actions={
          <Link to="/cv" className={buttonClass({ variant: "secondary" })}>
            Apri CV e versioni
          </Link>
        }
      />

      {error ? (
        <Note tone="error" title="Profilo non disponibile">
          {error}
        </Note>
      ) : null}

      <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_360px]">
        <div className="space-y-10">
          <form onSubmit={handleSave} data-tour="profile-links" className="space-y-5">
          <div>
            <h2 className="text-[20px]">Link professionali</h2>
            <p className="mt-2 max-w-[58ch] text-sm leading-relaxed text-ink-soft">
              Aggiungi portfolio e LinkedIn al tuo profilo.
            </p>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Portfolio" htmlFor="portfolio" hint="Facoltativo. Solo pagine pubbliche.">
              <TextInput
                id="portfolio"
                type="url"
                value={portfolio}
                onChange={(event) => setPortfolio(event.target.value)}
                placeholder="https://"
              />
            </Field>
            <Field label="LinkedIn" htmlFor="linkedin" hint="Facoltativo. Il profilo non viene modificato.">
              <TextInput
                id="linkedin"
                type="url"
                value={linkedin}
                onChange={(event) => setLinkedin(event.target.value)}
                placeholder="https://www.linkedin.com/in/..."
              />
            </Field>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <Button type="submit" disabled={saving}>
              {saving ? "Salvataggio…" : "Salva link"}
            </Button>
          </div>

          {saveError ? (
            <Note tone="error" title="Link non salvati">
              {saveError}
            </Note>
          ) : saveResult ? (
            <Note
              tone={saveResult.data ? "success" : "info"}
              title={saveResult.data ? "Link salvati" : "Link non salvati"}
            >
              {saveResult.notice ?? "Il profilo è stato aggiornato sul backend."}
            </Note>
          ) : null}
        </form>

        <section data-tour="profile-cv" className="rounded-2xl border border-rule bg-surface p-5 sm:p-6" aria-labelledby="cv-upload-title">
          <div className="flex items-start gap-4">
            <span className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-pop-soft text-pop">
              <FileUp size={21} aria-hidden />
            </span>
            <div>
              <h2 id="cv-upload-title" className="text-[20px] font-bold tracking-tight">Il tuo CV</h2>
              <p className="mt-1 text-[13px] leading-relaxed text-ink-soft">
                Carica un PDF per estrarre esperienze, competenze e formazione.
              </p>
            </div>
          </div>
          <label className="mt-5 flex min-h-28 cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-rule-strong bg-paper/70 px-4 py-5 text-center transition-colors hover:border-pop hover:bg-pop-soft/50">
            <input
              type="file"
              accept="application/pdf,.pdf"
              onChange={handleCvUpload}
              disabled={uploadingCv}
              data-testid="cv-upload"
              className="sr-only"
            />
            {uploadingCv ? (
              <span className="text-sm font-semibold text-pop">Lettura del CV in corso…</span>
            ) : (
              <>
                <span className="text-sm font-semibold text-ink">Scegli un PDF</span>
                <span className="mt-1 text-[12px] text-ink-soft">Massimo 8 MB</span>
              </>
            )}
          </label>
          {uploadError ? <p role="alert" className="mt-3 text-[13px] text-alert">{uploadError}</p> : null}
          {parsedCv ? (
            <div className="mt-4 rounded-xl bg-verified-soft p-4">
              <div className="flex items-center gap-2 text-verified">
                <Check size={16} aria-hidden />
                <p className="text-[13px] font-semibold">CV letto correttamente</p>
              </div>
              <p className="mt-2 text-[14px] font-semibold text-ink">{parsedCv.content.fullName}</p>
              {parsedCv.content.headline ? <p className="text-[13px] text-ink-soft">{parsedCv.content.headline}</p> : null}
              <div className="mt-3 flex flex-wrap gap-2 text-[12px] text-ink-soft">
                <span>{parsedCv.content.experience.length} esperienze</span>
                <span>{parsedCv.content.skills.length} competenze</span>
                <span>{parsedCv.content.education.length} titoli di studio</span>
              </div>
              {parsedCv.parseMeta?.pages ? (
                <p className="mt-2 text-[12px] text-ink-soft">
                  {parsedCv.parseMeta.pages} {parsedCv.parseMeta.pages === 1 ? "pagina" : "pagine"}
                  {parsedCv.parseMeta.ocrUsed ? " · letto da scansione" : ""}
                </p>
              ) : null}
              {parsedCv.parseMeta?.warnings.length ? (
                <ul className="mt-3 space-y-1 text-[12px] text-[#8b5a12]">
                  {parsedCv.parseMeta.warnings.map((warning) => <li key={warning}>{warning}</li>)}
                </ul>
              ) : null}
              <Link to="/cv" className="mt-4 inline-flex items-center gap-2 text-[13px] font-semibold text-pop hover:underline">
                <FileText size={15} aria-hidden />
                Apri il CV estratto
              </Link>
            </div>
          ) : null}
        </section>
        </div>

        <aside className="space-y-6 lg:sticky lg:top-8 lg:self-start">
          <div className="rounded-2xl border border-rule bg-surface p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="font-sans text-[13px] font-semibold">Riepilogo</h2>
            </div>

            {loading ? (
              <div className="mt-4 space-y-3">
                <SkeletonBlock className="h-6 w-2/3" />
                <SkeletonBlock className="h-3 w-full" />
                <SkeletonBlock className="h-3 w-5/6" />
                <SkeletonBlock className="h-20 w-full" />
              </div>
            ) : profile ? (
              <>
                <p className="mt-3 font-serif text-[24px] leading-tight">
                  {profile.headline || "Profilo non ancora compilato"}
                </p>
                {meta || profile.updatedAt ? (
                  <p className="mt-1 text-[13px] text-ink-soft">
                    {meta}
                    {meta && profile.updatedAt ? ". " : ""}
                    {profile.updatedAt ? `Aggiornato il ${formatDate(profile.updatedAt)}.` : ""}
                  </p>
                ) : null}
                {profile.summary ? (
                  <p className="mt-4 text-[13px] leading-relaxed text-ink-soft">{profile.summary}</p>
                ) : null}

                {profile.links.length > 0 ? (
                  <div className="mt-5 space-y-2 border-t border-rule pt-4">
                    {profile.links.map((link) => {
                      const href = safeExternalUrl(link.url);
                      return href ? (
                        <a
                          key={link.label}
                          href={href}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="block truncate text-[13px] underline decoration-rule-strong underline-offset-4 hover:decoration-ink"
                        >
                          {link.label}
                        </a>
                      ) : (
                        <span key={link.label} className="block truncate text-[13px] text-ink-soft">
                          {link.label} (link non valido)
                        </span>
                      );
                    })}
                  </div>
                ) : null}

                {profile.preferences.targetRoles.length > 0 || profile.preferences.salaryTarget ? (
                  <div className="mt-5 border-t border-rule pt-4">
                    <p className="text-[12px] font-medium text-ink-soft">Preferenze</p>
                    <p className="mt-1 text-[13px] leading-relaxed">
                      {[profile.preferences.targetRoles.join(", "), profile.preferences.locations.join(", ")]
                        .filter(Boolean)
                        .join(". ")}
                    </p>
                    {profile.preferences.salaryTarget ? (
                      <p className="mt-1 text-[13px] text-ink-soft">
                        Obiettivo: {formatAmount(profile.preferences.salaryTarget, "EUR")} all'anno.
                      </p>
                    ) : null}
                  </div>
                ) : null}
              </>
            ) : error ? (
              <p className="mt-3 text-[13px] leading-relaxed text-ink-soft">
                Impossibile caricare il profilo. Riprova tra poco.
              </p>
            ) : null}
          </div>

          {!loading && !error && facts.length === 0 ? (
            <EmptyState
              title="Il profilo è ancora vuoto"
              description="Carica il CV in PDF: estraiamo ruoli, competenze, lingue e formazione. Da lì parte la prima ricerca e il punteggio di affinità."
              action={
                <Link to="/benvenuto" className={buttonClass()}>
                  Carica il CV
                </Link>
              }
            />
          ) : null}

          <FactGroup title="Esperienza" facts={facts.filter((fact) => fact.kind === "experience")} />
          <FactGroup title="Competenze tecniche" facts={technicalSkills} />
          <FactGroup title="Soft skill" facts={softSkills} />
          <FactGroup
            title="Lingue e formazione"
            facts={facts.filter((fact) => fact.kind === "language" || fact.kind === "education")}
          />
        </aside>
      </div>
    </>
  );
}
