import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Badge } from "../components/Badge";
import { Button, buttonClass } from "../components/Button";
import { DiffRow, type Decision } from "../components/DiffRow";
import { EmptyState } from "../components/EmptyState";
import { FeedbackButton } from "../components/FeedbackButton";
import { Note } from "../components/Note";
import { RateLimitNote } from "../components/RateLimitNote";
import { PageHeader } from "../components/PageHeader";
import { SkeletonBlock } from "../components/Skeleton";
import { StepFlow } from "../components/StepFlow";
import { ComingSoonTools } from "../components/ComingSoon";
import { UsageBlockedNote, UsageHint, usageAllows } from "../components/UsageMeter";
import { api } from "../lib/api";
import { useAppState } from "../lib/appState";
import { describeFailure } from "../lib/errors";
import useAsync from "../lib/useAsync";
import type { UsageResponse } from "../lib/usage";
import type { CvChange, Job } from "../types";

export default function Tailoring() {
  const { jobId = "" } = useParams();
  const { approvedCvJobId, approveCv } = useAppState();
  const [liveChanges, setLiveChanges] = useState<CvChange[] | null>(null);
  const [generating, setGenerating] = useState(false);
  const [generationError, setGenerationError] = useState<string | null>(null);
  const { data: usage } = useAsync<UsageResponse | null>("usage:tailoring", async () => {
    try {
      return await api.getUsage();
    } catch {
      return null;
    }
  });
  const { data: result, loading, error } = useAsync(`tailoring:${jobId}`, async () => {
    const [jobResult, changesResult] = await Promise.all([
      api.getJob(jobId),
      api.getCvChanges(jobId),
    ]);
    return {
      job: jobResult.data,
      changes: changesResult.data,
      notice: changesResult.notice ?? jobResult.notice,
    };
  });

  useEffect(() => {
    setLiveChanges(null);
    setGenerationError(null);
  }, [jobId]);

  async function generate() {
    setGenerating(true);
    setGenerationError(null);
    try {
      const generated = await api.createTailoring(jobId);
      setLiveChanges(generated.data);
    } catch (cause) {
      setGenerationError(
        describeFailure(cause, "Non è stato possibile generare la proposta."),
      );
    } finally {
      setGenerating(false);
    }
  }

  async function approveAdapted(accepted: string[]) {
    const version = await api.acceptTailoring(jobId, accepted);
    await api.approveCvVersion(version.id);
    approveCv(jobId);
  }

  if (loading) {
    return (
      <>
        <SkeletonBlock className="h-8 w-1/2" />
        <div className="mt-6 space-y-4">
          <SkeletonBlock className="h-16 w-full" />
          <SkeletonBlock className="h-64 w-full" />
        </div>
      </>
    );
  }

  if (error) {
    return (
      <>
        <PageHeader
          title="Adattamento del CV"
          description="Confronto tra il CV attuale e la proposta per questo annuncio."
        />
        <Note tone="error" title="Accesso alla proposta non riuscito">
          {error}
        </Note>
      </>
    );
  }

  const job = result?.job ?? null;
  const changes = liveChanges ?? result?.changes ?? [];

  if (!job) {
    return (
      <EmptyState
        title="Annuncio non disponibile"
        description="Non riesco a collegare questa revisione a un annuncio. Torna alla ricerca e riapri il dettaglio."
        action={
          <Link to="/ricerca" className={buttonClass()}>
            Torna alla ricerca
          </Link>
        }
      />
    );
  }

  return (
    <TailoringWorkspace
      key={job.id}
      job={job}
      changes={changes}
      approved={approvedCvJobId === job.id}
      generating={generating}
      generationError={generationError}
      onGenerate={generate}
      onApprove={approveAdapted}
      notice={result?.notice}
      usage={usage}
    />
  );
}

function TailoringWorkspace({
  job,
  changes,
  approved,
  generating,
  generationError,
  onGenerate,
  onApprove,
  notice,
  usage,
}: {
  job: Job;
  changes: CvChange[];
  approved: boolean;
  generating: boolean;
  generationError: string | null;
  onGenerate: () => Promise<void>;
  onApprove: (accepted: string[]) => Promise<void>;
  notice?: string;
  usage: UsageResponse | null;
}) {
  const tailoringAllowed = usageAllows(usage, "tailoring");
  const [decisions, setDecisions] = useState<Record<string, Decision>>(() =>
    Object.fromEntries(changes.map((change) => [change.id, change.status])),
  );
  const [saving, setSaving] = useState(false);
  const [approvalError, setApprovalError] = useState<string | null>(null);

  useEffect(() => {
    setDecisions(Object.fromEntries(changes.map((change) => [change.id, change.status])));
  }, [changes]);

  useEffect(() => {
    if (!approved) return;
    setDecisions(Object.fromEntries(changes.map((change) => [change.id, "accepted"])));
  }, [approved, changes]);

  const pending = changes.filter((change) => decisions[change.id] === "pending").length;
  const accepted = changes.filter((change) => decisions[change.id] === "accepted").length;

  async function saveAndApprove() {
    setSaving(true);
    setApprovalError(null);
    try {
      await onApprove(
        changes
          .filter((change) => decisions[change.id] === "accepted")
          .map((change) => change.adapted),
      );
    } catch (cause) {
      setApprovalError(
        cause instanceof Error ? cause.message : "Non è stato possibile approvare il CV.",
      );
    } finally {
      setSaving(false);
    }
  }

  function decide(changeId: string, decision: Decision) {
    setDecisions((current) => ({ ...current, [changeId]: decision }));
  }

  function acceptAll() {
    setDecisions((current) => {
      const next = { ...current };
      changes.forEach((change) => {
        next[change.id] = "accepted";
      });
      return next;
    });
  }

  return (
    <>
      <PageHeader
        title="Adattamento del CV"
        description={`Confronta le modifiche proposte per ${job.title} da ${job.company}. Ogni modifica cita il motivo e resta modificabile.`}
        actions={
          <Link to={`/annunci/${job.id}`} className={buttonClass({ variant: "secondary" })}>
            Apri annuncio
          </Link>
        }
      />

      <div className="mt-4">
        <Note tone="info" title="Generato con AI: controlla ogni modifica prima di approvare">
          Il modello riordina e riformula ciò che è già nel tuo CV, ma può sbagliare o inventare
          un dettaglio. Accetta solo le modifiche che corrispondono alla tua esperienza reale.
        </Note>
      </div>

      {notice ? (
        <div className="mt-4">
          <Note title="Origine della proposta">{notice}</Note>
        </div>
      ) : null}

      <StepFlow
        steps={[
          { label: "Analisi annuncio", detail: "Requisiti e parole chiave", state: "done" },
          { label: "Proposta", detail: "Bozza generata dall'agente CV", state: "done" },
          {
            label: "Revisione",
            detail: approved ? "Approvata" : `${pending} da rivedere`,
            state: approved ? "done" : "current",
          },
        ]}
      />

      {approved ? (
        <div className="mt-6">
          <Note tone="success" title="CV adattato approvato">
            La lettera è sbloccata per questo annuncio.{" "}
            <Link to={`/lettera/${job.id}`} className="underline underline-offset-4">
              Apri la lettera
            </Link>
            . Puoi anche rivedere la versione approvata in{" "}
            <Link to="/cv" className="underline underline-offset-4">
              CV e versioni
            </Link>
            .
          </Note>
        </div>
      ) : null}

      <div className="mt-4">
        <UsageBlockedNote usage={usage} kind="tailoring" />
      </div>

      <ComingSoonTools className="mt-4" />

      {generationError ? (
        <div className="mt-4 space-y-3">
          <RateLimitNote message={generationError} />
          <Note tone="error" title="Adattamento non riuscito">
            {generationError}
          </Note>
        </div>
      ) : null}

      {changes.length === 0 ? (
        <div className="mt-6">
          <EmptyState
            title="Nessuna proposta per questo annuncio"
            description="Genera una proposta di adattamento: l'agente riordina e riformula solo ciò che è già nel CV, senza inventare esperienze."
            action={
              <div className="flex flex-col items-center gap-2">
                <Button
                  onClick={() => void onGenerate()}
                  disabled={generating || !tailoringAllowed}
                  data-testid="tailoring-generate"
                >
                  {generating ? "Generazione in corso…" : "Genera adattamento"}
                </Button>
                <UsageHint usage={usage} kind="tailoring" />
              </div>
            }
          />
        </div>
      ) : (
        <>
          <div className="mt-6 flex flex-wrap items-center justify-between gap-3">
            <p className="text-[13px] text-ink-soft">
              {accepted === 1 ? "1 modifica accettata" : `${accepted} modifiche accettate`} su{" "}
              {changes.length}. Le proposte non applicate lasciano il CV com'è.
            </p>
            <Badge tone="marker">{pending > 0 ? `${pending} da rivedere` : "Revisione completa"}</Badge>
          </div>

          <div className="mt-2 flex justify-end">
            <FeedbackButton
              page={`/tailoring/${job.id}`}
              jobId={job.id}
              compact
              label="Questo suggerimento è sbagliato"
            />
          </div>

          <section className="mt-2" aria-label="Modifiche proposte">
            {changes.map((change) => (
              <DiffRow
                key={change.id}
                change={change}
                decision={decisions[change.id] ?? change.status}
                locked={approved}
                onDecide={decide}
              />
            ))}
          </section>

          <div className="mt-6 flex flex-wrap items-center gap-3">
            {approved ? null : (
              <Button
                variant="secondary"
                onClick={acceptAll}
                disabled={pending === 0}
                data-testid="tailoring-accept-all"
              >
                Accetta tutte le proposte
              </Button>
            )}
            <div className="ml-auto flex flex-wrap items-center gap-3">
              <p className="text-[13px] text-ink-soft">
                {pending === 0
                  ? "Puoi approvare la versione adattata."
                  : pending === 1
                    ? "Resta 1 modifica da rivedere."
                    : `Restano ${pending} modifiche da rivedere.`}
              </p>
              {approved ? (
                <Link to={`/lettera/${job.id}`} className={buttonClass()}>
                  Apri la lettera
                </Link>
              ) : (
                <Button
                  onClick={() => void saveAndApprove()}
                  disabled={pending > 0 || accepted === 0 || saving}
                  data-testid="tailoring-accept"
                >
                  {saving ? "Salvataggio…" : "Approva CV adattato"}
                </Button>
              )}
            </div>
          </div>

          {approvalError ? (
            <Note tone="error" title="Approvazione non riuscita">
              {approvalError}
            </Note>
          ) : null}

          <p className="mt-4 text-[12px] leading-relaxed text-ink-soft">
            L'approvazione salva una nuova versione e sblocca la lettera. Nessuna candidatura viene
            inviata da questa pagina.
          </p>
        </>
      )}
    </>
  );
}
