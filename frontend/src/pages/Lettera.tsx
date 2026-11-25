import { useEffect, useState } from "react";
import { Download, Mail } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { Badge } from "../components/Badge";
import { Button, buttonClass } from "../components/Button";
import { EmptyState } from "../components/EmptyState";
import { Note } from "../components/Note";
import { PageHeader } from "../components/PageHeader";
import { SkeletonBlock } from "../components/Skeleton";
import { api } from "../lib/api";
import { useAppState } from "../lib/appState";
import useAsync from "../lib/useAsync";
import type { LetterView } from "../types";

const MAX_RECOMMENDED = 1800;

export default function Lettera() {
  const { jobId = "" } = useParams();
  const { approvedCvJobId } = useAppState();

  const { data: jobResult, loading: jobLoading, error: jobError } = useAsync(`job:${jobId}`, () =>
    api.getJob(jobId),
  );
  const { data: letterResult, loading: letterLoading, error: letterError } = useAsync(
    `letter:${jobId}`,
    () => api.getLetter(jobId),
  );
  const { data: cvResult, loading: cvLoading, error: cvError } = useAsync(
    `approved-cv:${jobId}`,
    () => api.getApprovedCvVersion(jobId),
  );
  const job = jobResult?.data ?? null;
  const approvedVersion = cvResult ?? null;
  const approved = Boolean(approvedVersion) || approvedCvJobId === jobId;
  const [liveLetter, setLiveLetter] = useState<LetterView | null | undefined>(undefined);
  const letter = liveLetter === undefined ? letterResult?.data ?? null : liveLetter;
  const error = jobError ?? letterError ?? cvError;

  const [text, setText] = useState("");
  const [saved, setSaved] = useState(false);
  const [ready, setReady] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [saving, setSaving] = useState(false);
  const [approving, setApproving] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [recipient, setRecipient] = useState("");
  const [sending, setSending] = useState(false);
  const [sent, setSent] = useState(false);
  const [downloading, setDownloading] = useState(false);

  async function downloadPdf() {
    if (!letter?.id) return;
    setDownloading(true);
    setActionError(null);
    try {
      await api.downloadLetterPdf(letter.id, `lettera-${jobId || "applyme"}.pdf`);
    } catch (cause) {
      setActionError(cause instanceof Error ? cause.message : "Il PDF non è disponibile.");
    } finally {
      setDownloading(false);
    }
  }

  useEffect(() => {
    if (letter) setText(letter.content);
  }, [letter]);

  async function generateLetter() {
    if (!approvedVersion) return;
    setGenerating(true);
    setActionError(null);
    try {
      const created = await api.generateLetter(jobId, approvedVersion.id);
      setLiveLetter(created);
      setText(created.content);
    } catch (cause) {
      setActionError(
        cause instanceof Error ? cause.message : "Non è stato possibile generare la lettera.",
      );
    } finally {
      setGenerating(false);
    }
  }

  async function saveDraft() {
    if (!letter?.id) return;
    setSaving(true);
    setActionError(null);
    try {
      const updated = await api.saveLetter(letter.id, text);
      setLiveLetter(updated);
      setSaved(true);
      setReady(false);
    } catch (cause) {
      setActionError(cause instanceof Error ? cause.message : "Non è stato possibile salvare la bozza.");
    } finally {
      setSaving(false);
    }
  }

  async function approveLetter() {
    if (!letter?.id) return;
    setApproving(true);
    setActionError(null);
    try {
      const current = text !== letter.content ? await api.saveLetter(letter.id, text) : letter;
      const approvedLetter = await api.approveLetter(current.id ?? letter.id);
      setLiveLetter(approvedLetter);
      setSaved(false);
      setReady(true);
    } catch (cause) {
      setActionError(
        cause instanceof Error ? cause.message : "Non è stato possibile approvare la lettera.",
      );
    } finally {
      setApproving(false);
    }
  }

  async function sendApplication() {
    if (!approvedVersion || !letter?.id || letter.status !== "approved") return;
    setSending(true);
    setActionError(null);
    try {
      await api.sendApplication({
        jobId,
        cvVersionId: approvedVersion.id,
        letterId: letter.id,
        toEmail: recipient.trim(),
      });
      setSent(true);
    } catch (cause) {
      setActionError(cause instanceof Error ? cause.message : "Invio non riuscito.");
    } finally {
      setSending(false);
    }
  }

  const description = job
    ? `Bozza per ${job.title} da ${job.company}. Modifica il testo, approvalla e invia la candidatura via email con CV e lettera.`
    : "Bozza della lettera di presentazione collegata all'annuncio.";

  if (!approved && !cvLoading) {
    return (
      <>
        <PageHeader title="Lettera di presentazione" description={description} />
        <Note tone="info" title="Prima serve l'approvazione del CV">
          La lettera si genera dal CV adattato e approvato per questo annuncio. Apri la revisione,
          controlla le modifiche e approva la versione che vuoi usare.
        </Note>
        <div className="mt-5">
          <Link to={`/tailoring/${jobId}`} className={buttonClass()}>
            Vai alla revisione del CV
          </Link>
        </div>
        <p className="mt-6 max-w-[65ch] text-[12px] leading-relaxed text-ink-soft">
          Nessuna lettera viene generata o inviata senza il tuo passaggio esplicito.
        </p>
      </>
    );
  }

  if (jobLoading || letterLoading || cvLoading) {
    return (
      <>
        <SkeletonBlock className="h-8 w-1/2" />
        <div className="mt-6 grid gap-8 lg:grid-cols-2">
          <SkeletonBlock className="h-[420px] w-full" />
          <SkeletonBlock className="h-[420px] w-full" />
        </div>
      </>
    );
  }

  if (error) {
    return (
      <>
        <PageHeader title="Lettera di presentazione" description={description} />
        <Note tone="error" title="Accesso alla lettera non riuscito">
          {error}
        </Note>
      </>
    );
  }

  if (!letter) {
    return (
      <>
        <PageHeader title="Lettera di presentazione" description={description} />
        <EmptyState
          title="Nessuna bozza per questo annuncio"
          description="Genera la lettera dal CV adattato e approvato. Potrai modificarla, approvarla e inviarla via email con il CV in allegato."
          action={
            <Button onClick={() => void generateLetter()} disabled={generating}>
              {generating ? "Generazione in corso…" : "Genera lettera"}
            </Button>
          }
        />
        {actionError ? (
          <div className="mt-4">
            <Note tone="error" title="Generazione non riuscita">
              {actionError}
            </Note>
          </div>
        ) : null}
      </>
    );
  }

  const tooLong = text.length > MAX_RECOMMENDED;

  return (
    <>
      <PageHeader
        title="Lettera di presentazione"
        description={description}
        actions={
          letter.status === "approved" ? (
            <Badge tone="verified">Lettera approvata</Badge>
          ) : (
            <Badge tone="neutral">Bozza non approvata</Badge>
          )
        }
      />

      {letter.warnings && letter.warnings.length > 0 ? (
        <div className="mb-5">
          <Note title="Avvisi sulla lettera">{letter.warnings.join(" ")}</Note>
        </div>
      ) : null}

      {actionError ? (
        <div className="mb-5">
          <Note tone="error" title="Operazione non riuscita">
            {actionError}
          </Note>
        </div>
      ) : null}

      {letterResult?.notice && letterResult.source === "api" ? (
        <div className="mb-5">
          <Note title="Aggiornamento">{letterResult.notice}</Note>
        </div>
      ) : null}

      <div className="grid gap-10 lg:grid-cols-2">
        <div>
          <label htmlFor="letter-text" className="block text-[13px] font-medium">
            Testo della lettera
          </label>
          <textarea
            id="letter-text"
            value={text}
            onChange={(event) => {
              setText(event.target.value);
              setSaved(false);
              setReady(false);
            }}
            className="mt-2 min-h-[420px] w-full rounded-xl border border-rule-strong bg-surface p-4 font-serif text-[15px] leading-[1.7] text-ink focus:border-pop focus:ring-2 focus:ring-pop/15"
          />
          <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[12px]">
            <span className={tooLong ? "text-alert" : "text-ink-soft"}>
              {text.length} caratteri{tooLong ? `, oltre i ${MAX_RECOMMENDED} consigliati` : ""}
            </span>
            <span className="text-ink-soft">
              Tono: {letter.tone}
            </span>
          </div>

          <div className="mt-5 flex flex-wrap gap-2">
            <Button
              onClick={() => void saveDraft()}
              disabled={text.trim().length === 0 || saving}
            >
              {saving ? "Salvataggio…" : "Salva bozza"}
            </Button>
            <Button
              variant="secondary"
              onClick={() => void generateLetter()}
              disabled={generating}
            >
              {generating ? "Generazione…" : "Rigenera proposta"}
            </Button>
            <Button
              variant="ghost"
              onClick={() => void approveLetter()}
              disabled={text.trim().length < 80 || approving || letter.status === "approved"}
            >
              {approving ? "Approvazione…" : letter.status === "approved" ? "Approvata" : "Approva lettera"}
            </Button>
            <Button
              variant="ghost"
              onClick={() => void downloadPdf()}
              disabled={downloading || !letter.id}
            >
              <Download size={15} aria-hidden />
              {downloading ? "Preparo il PDF…" : "Scarica PDF"}
            </Button>
          </div>

          <div className="mt-4 space-y-2" aria-live="polite">
            {saved ? (
              <Note tone="success" title="Bozza salvata">
                Le modifiche sono salvate nel backend.
              </Note>
            ) : null}
            {ready ? (
              <Note tone="success" title="Lettera approvata">
                Ora puoi inviare la candidatura via email con CV e lettera in allegato.
              </Note>
            ) : null}
          </div>

          <p className="mt-5 text-[12px] leading-relaxed text-ink-soft">
            La generazione automatica userà il CV approvato e i requisiti dell'annuncio. Il testo
            resta sempre modificabile.
          </p>
        </div>

        <div>
          <p className="mb-3 text-[13px] text-ink-soft">Anteprima del foglio</p>
          <div className="sheet px-7 py-9 sm:px-10">
            <p className="whitespace-pre-wrap font-serif text-[15px] leading-[1.75]">
              {text || "La lettera è vuota."}
            </p>
          </div>
          <p className="mt-3 text-[12px] text-ink-soft">
            Controlla nome dell'azienda, ruolo e riferimenti prima dell'invio.
          </p>
        </div>
      </div>

      <section className="mt-10 border-t border-rule pt-6">
        <h2 className="text-[20px]">Invia la candidatura</h2>
        {letter.status === "approved" && approvedVersion ? (
          <>
            <p className="mt-2 max-w-[65ch] text-[13px] leading-relaxed text-ink-soft">
              La mail parte dalla tua casella configurata e allega il CV adattato approvato e questa
              lettera in PDF. Controlla l'indirizzo del destinatario prima di inviare.
            </p>
            <div className="mt-4 flex max-w-xl flex-col gap-2 sm:flex-row">
              <div className="flex-1">
                <label htmlFor="application-email" className="block text-[12px] font-medium">
                  Email del destinatario
                </label>
                <input
                  id="application-email"
                  type="email"
                  value={recipient}
                  onChange={(event) => {
                    setRecipient(event.target.value);
                    setSent(false);
                  }}
                  placeholder="recruiting@azienda.it"
                  className="mt-1.5 h-10 w-full rounded-lg border border-rule-strong bg-surface px-3 text-sm placeholder:text-ink-soft/60 focus:border-pop focus:ring-2 focus:ring-pop/15"
                />
              </div>
              <Button
                className="sm:mt-[22px] sm:h-10"
                onClick={() => void sendApplication()}
                disabled={sending || recipient.trim().length < 3}
              >
                <Mail size={15} aria-hidden />
                {sending ? "Invio…" : "Invia via email"}
              </Button>
            </div>
            <p className="mt-2 text-[12px] text-ink-soft">
              Allegati: CV adattato approvato e lettera di presentazione, entrambi in PDF.
            </p>
            {sent ? (
              <div className="mt-4 max-w-xl">
                <Note tone="success" title="Candidatura inviata">
                  La mail è stata inviata. La candidatura è tracciata in{" "}
                  <Link to="/applicazioni" className="underline underline-offset-4">
                    Applicazioni
                  </Link>
                  .
                </Note>
              </div>
            ) : null}
          </>
        ) : (
          <div className="mt-3 max-w-xl">
            <Note tone="info" title="Prima approva la lettera">
              Salva e approva il testo: solo una lettera approvata può essere allegata alla
              candidatura.
            </Note>
          </div>
        )}
      </section>
    </>
  );
}
