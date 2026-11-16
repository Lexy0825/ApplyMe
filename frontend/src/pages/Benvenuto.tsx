import { useState, type ChangeEvent } from "react";
import { Check, FileText, Loader2, Search, ShieldCheck } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { Badge } from "../components/Badge";
import { Button } from "../components/Button";
import { Note } from "../components/Note";
import { api } from "../lib/api";
import type { CvVersion, ProfileExtraction } from "../types";

type Stage = "idle" | "parsing" | "profiling" | "done";

function StageRow({
  label,
  state,
  hint,
}: {
  label: string;
  state: "pending" | "active" | "done";
  hint?: string;
}) {
  return (
    <li className="flex items-start gap-3">
      <span
        className={
          state === "done"
            ? "mt-0.5 flex size-5 shrink-0 items-center justify-center rounded-full bg-verified-soft text-verified"
            : state === "active"
              ? "mt-0.5 flex size-5 shrink-0 items-center justify-center rounded-full bg-pop-soft text-pop"
              : "mt-0.5 flex size-5 shrink-0 items-center justify-center rounded-full border border-rule-strong text-ink-soft"
        }
        aria-hidden
      >
        {state === "done" ? (
          <Check size={13} />
        ) : state === "active" ? (
          <Loader2 size={13} className="animate-spin" />
        ) : (
          <span className="size-1.5 rounded-full bg-current" />
        )}
      </span>
      <div className="min-w-0">
        <p
          className={
            state === "pending"
              ? "text-[13px] font-medium text-ink-soft"
              : "text-[13px] font-medium text-ink"
          }
        >
          {label}
        </p>
        {hint ? <p className="text-[12px] text-ink-soft">{hint}</p> : null}
      </div>
    </li>
  );
}

export default function Benvenuto() {
  const navigate = useNavigate();
  const [stage, setStage] = useState<Stage>("idle");
  const [parsed, setParsed] = useState<CvVersion | null>(null);
  const [extraction, setExtraction] = useState<ProfileExtraction | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [fileName, setFileName] = useState<string | null>(null);

  const busy = stage === "parsing" || stage === "profiling";

  async function readCv(file: File) {
    setError(null);
    setExtraction(null);
    setParsed(null);
    setFileName(file.name);
    setStage("parsing");
    try {
      const version = await api.uploadAndParseCv(file);
      setParsed(version);
      setStage("profiling");
      await buildProfile(version);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Non è stato possibile leggere il CV.");
      setStage("idle");
    }
  }

  async function buildProfile(version: CvVersion) {
    setError(null);
    setStage("profiling");
    try {
      const outcome = await api.extractProfileFromVersion(version.id);
      setExtraction(outcome.data);
      setStage("done");
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : "Non è stato possibile costruire il profilo dal CV.",
      );
      setStage("idle");
    }
  }

  async function handleFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.currentTarget.files?.[0];
    event.currentTarget.value = "";
    if (!file) return;
    await readCv(file);
  }

  const counts = extraction
    ? [
        { label: "esperienze", value: extraction.facts.filter((fact) => fact.kind === "experience").length },
        {
          label: "competenze tecniche",
          value: extraction.facts.filter(
            (fact) => fact.kind === "skill" && fact.category !== "soft",
          ).length,
        },
        {
          label: "soft skill",
          value: extraction.facts.filter(
            (fact) => fact.kind === "skill" && fact.category === "soft",
          ).length,
        },
        { label: "formazione", value: extraction.facts.filter((fact) => fact.kind === "education").length },
      ].filter((item) => item.value > 0)
    : [];

  return (
    <div className="min-h-dvh bg-paper px-4 py-10 sm:py-16">
      <div className="mx-auto w-full max-w-[700px]">
        <Link to="/profilo" className="inline-block font-sans text-[24px] font-bold tracking-tight">
          ApplyMe<span className="text-pop">.</span>
        </Link>

        <p className="mt-10 text-[11px] font-semibold uppercase tracking-[0.18em] text-ink-soft">
          Primo accesso
        </p>
        <h1 className="mt-3 font-serif text-[36px] leading-[1.05] tracking-tight sm:text-[46px]">
          Partiamo dal tuo CV.
        </h1>
        <p className="mt-4 max-w-[56ch] text-[15px] leading-relaxed text-ink-soft">
          Carica il PDF: leggiamo esperienze, competenze e formazione e costruiamo il profilo che
          useremo per cercare e valutare gli annunci. Puoi cambiare tutto in seguito.
        </p>

        <section className="mt-8 rounded-2xl border border-rule bg-surface p-5 sm:p-6">
          <label
            className={
              busy
                ? "flex min-h-36 flex-col items-center justify-center rounded-xl border-2 border-dashed border-rule bg-paper/60 px-4 py-6 text-center"
                : "flex min-h-36 cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-rule-strong bg-paper/70 px-4 py-6 text-center transition-colors hover:border-pop hover:bg-pop-soft/50"
            }
          >
            <input
              type="file"
              accept="application/pdf,.pdf"
              onChange={handleFile}
              disabled={busy}
              className="sr-only"
            />
            {busy ? (
              <>
                <Loader2 size={22} className="animate-spin text-pop" aria-hidden />
                <span className="mt-3 text-sm font-semibold text-pop">
                  {stage === "parsing" ? "Lettura del PDF in corso…" : "Estrazione del profilo in corso…"}
                </span>
                <span className="mt-1 text-[12px] text-ink-soft">Può richiedere qualche decina di secondi.</span>
              </>
            ) : (
              <>
                <FileText size={22} className="text-ink-soft" aria-hidden />
                <span className="mt-3 text-sm font-semibold text-ink">
                  {parsed ? "Carica un altro PDF" : "Scegli il tuo CV"}
                </span>
                <span className="mt-1 text-[12px] text-ink-soft">PDF con testo o scansione, massimo 8 MB</span>
              </>
            )}
          </label>

          {fileName && (busy || parsed) ? (
            <p className="mt-3 truncate text-[12px] text-ink-soft">{fileName}</p>
          ) : null}

          {stage !== "idle" || parsed ? (
            <ol className="mt-5 space-y-3 border-t border-rule pt-4">
              <StageRow
                label="Lettura del PDF"
                state={parsed ? "done" : stage === "parsing" ? "active" : "pending"}
                hint={parsed ? `${parsed.content.experience.length} esperienze, ${parsed.content.skills.length} competenze` : undefined}
              />
              <StageRow
                label="Costruzione del profilo"
                state={
                  extraction ? "done" : stage === "profiling" ? "active" : "pending"
                }
              />
            </ol>
          ) : null}

          {error ? (
            <div className="mt-4">
              <Note tone="error" title="Qualcosa non ha funzionato">
                {error}
              </Note>
              {parsed && stage === "idle" ? (
                <div className="mt-3">
                  <Button onClick={() => buildProfile(parsed)}>
                    Riprova l’estrazione del profilo
                  </Button>
                </div>
              ) : null}
            </div>
          ) : null}

          {extraction ? (
            <div className="mt-5 rounded-xl bg-verified-soft p-4">
              <div className="flex flex-wrap items-center gap-2">
                <span className="flex items-center gap-2 text-verified">
                  <Check size={16} aria-hidden />
                  <p className="text-[13px] font-semibold">Profilo creato dal CV</p>
                </span>
                <Badge
                  tone={extraction.isMock ? "marker" : "verified"}
                  title={
                    extraction.isMock
                      ? "Profilo generato dal provider demo: non è output di un modello reale"
                      : "Profilo generato da un modello reale, non dal provider demo"
                  }
                >
                  {extraction.isMock ? "Demo" : "Profilo reale"}
                </Badge>
              </div>
              {extraction.headline ? (
                <p className="mt-2 font-serif text-[22px] leading-tight text-ink">
                  {extraction.headline}
                </p>
              ) : null}
              {extraction.summary ? (
                <p className="mt-2 text-[13px] leading-relaxed text-ink-soft">{extraction.summary}</p>
              ) : null}
              {counts.length > 0 ? (
                <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-[12px] text-ink-soft">
                  {counts.map((item) => (
                    <span key={item.label}>
                      {item.value} {item.label}
                    </span>
                  ))}
                </div>
              ) : null}
              {extraction.warnings.length > 0 ? (
                <ul className="mt-3 space-y-1 text-[12px] text-[#8b5a12]">
                  {extraction.warnings.map((warning) => (
                    <li key={warning}>{warning}</li>
                  ))}
                </ul>
              ) : null}
            </div>
          ) : null}

          <div className="mt-6 flex flex-wrap items-center gap-3">
            {extraction ? (
              <>
                <Button onClick={() => navigate("/profilo")}>Vai al profilo</Button>
                <Button variant="secondary" onClick={() => navigate("/ricerca")}>
                  <Search size={16} aria-hidden />
                  Cerca annunci
                </Button>
              </>
            ) : (
              <Button
                variant="ghost"
                size="sm"
                onClick={() => {
                  // Senza questo flag il gate di primo accesso riaprirebbe
                  // subito l'onboarding da ogni pagina della shell.
                  sessionStorage.setItem("applyme:onboarding-skipped", "1");
                  navigate("/profilo");
                }}
              >
                Salta per ora
              </Button>
            )}
          </div>
        </section>

        <p className="mt-6 flex items-start gap-2 text-[12px] leading-relaxed text-ink-soft">
          <ShieldCheck size={15} className="mt-0.5 shrink-0" aria-hidden />
          Il PDF resta nel tuo archivio privato e il profilo può essere modificato o cancellato dal
          profilo in qualsiasi momento.
        </p>
      </div>
    </div>
  );
}
