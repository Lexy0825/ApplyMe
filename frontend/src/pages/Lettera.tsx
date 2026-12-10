import { useEffect, useState } from "react";
import { ArrowRight, Download, ExternalLink, Mail } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { Badge } from "../components/Badge";
import { Button, buttonClass } from "../components/Button";
import { EmptyState } from "../components/EmptyState";
import { FeedbackButton } from "../components/FeedbackButton";
import { Note } from "../components/Note";
import { RateLimitNote } from "../components/RateLimitNote";
import { SendDialog, type SendDraft } from "../components/SendDialog";
import { ComingSoonTools } from "../components/ComingSoon";
import { UsageBlockedNote, UsageHint, usageAllows } from "../components/UsageMeter";
import { PageHeader } from "../components/PageHeader";
import { SkeletonBlock } from "../components/Skeleton";
import { api } from "../lib/api";
import { useAppState } from "../lib/appState";
import { useAuth } from "../lib/auth";
import { describeFailure, errorCode } from "../lib/errors";
import useAsync from "../lib/useAsync";
import type { UsageResponse } from "../lib/usage";
import type { LetterView } from "../types";

const MAX_RECOMMENDED = 1800;

export default function Lettera() {
  const { jobId = "" } = useParams();
  const { approvedCvJobId } = useAppState();
  const { user } = useAuth();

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
  // Recupero best-effort: l'email di candidatura sta nella pagina originale,
  // non nei dati della fonte.
  const { data: contact } = useAsync(`contact:${jobId}`, () => api.getJobContact(jobId));
  const { data: usage } = useAsync<UsageResponse | null>("usage:letter", async () => {
    try {
      return await api.getUsage();
    } catch {
      return null;
    }
  });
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
  const [dialogOpen, setDialogOpen] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);
  const [mismatchRequired, setMismatchRequired] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [downloadingCv, setDownloadingCv] = useState(false);
  const [cvTemplate, setCvTemplate] = useState<"modern" | "classic">("modern");

  /** Esegue un'azione, normalizza l'errore e restituisce `undefined` se fallisce. */
  async function run<T>(action: () => Promise<T>, failure: string): Promise<T | undefined> {
    setActionError(null);
    try {
      return await action();
    } catch (cause) {
      setActionError(describeFailure(cause, failure));
      return undefined;
    }
  }

  async function downloadPdf() {
    if (!letter?.id) return;
    setDownloading(true);
    await run(
      () => api.downloadLetterPdf(letter.id as string, `lettera-${jobId || "applyme"}.pdf`),
      "Il PDF non è disponibile.",
    );
    setDownloading(false);
  }

  async function downloadCv() {
    if (!approvedVersion) return;
    setDownloadingCv(true);
    await run(
      () =>
        api.downloadCvPdf(
          approvedVersion.id,
          `CV-${jobId || "applyme"}-${cvTemplate}.pdf`,
          cvTemplate,
        ),
      "Il PDF del CV non è disponibile.",
    );
    setDownloadingCv(false);
  }

  useEffect(() => {
    if (letter) setText(letter.content);
  }, [letter]);

  useEffect(() => {
    const first = contact?.emails[0]?.address;
    if (!first) return;
    setRecipient((current) => (current.trim() ? current : first));
  }, [contact]);

  async function generateLetter() {
    if (!approvedVersion) return;
    setGenerating(true);
    const created = await run(
      () => api.generateLetter(jobId, approvedVersion.id),
      "Non è stato possibile generare la lettera.",
    );
    if (created) {
      setLiveLetter(created);
      setText(created.content);
    }
    setGenerating(false);
  }

  async function saveDraft() {
    const id = letter?.id;
    if (!id) return;
    setSaving(true);
    const updated = await run(
      () => api.saveLetter(id, text),
      "Non è stato possibile salvare la bozza.",
    );
    if (updated) {
      setLiveLetter(updated);
      setSaved(true);
      setReady(false);
    }
    setSaving(false);
  }

  async function approveLetter() {
    const id = letter?.id;
    if (!id) return;
    setApproving(true);
    const approvedLetter = await run(async () => {
      const current = letter && text !== letter.content ? await api.saveLetter(id, text) : letter;
      return api.approveLetter(current?.id ?? id);
    }, "Non è stato possibile approvare la lettera.");
    if (approvedLetter) {
      setLiveLetter(approvedLetter);
      setSaved(false);
      setReady(true);
    }
    setApproving(false);
  }

  function openSendDialog() {
    if (recipient.trim().length < 3) return;
    setSendError(null);
    setMismatchRequired(false);
    setDialogOpen(true);
  }

  /**
   * L'invio vero e proprio. Se il backend rifiuta per dominio diverso, il
   * dialogo resta aperto con la conferma da spuntare: CV e lettera non si
   * perdono perché non sono mai stati ricreati.
   */
  async function performSend(draft: SendDraft) {
    if (!approvedVersion || !letter?.id || letter.status !== "approved") return;
    setSending(true);
    setSendError(null);
    try {
      await api.sendApplication({
        jobId,
        cvVersionId: approvedVersion.id,
        letterId: letter.id as string,
        toEmail: recipient.trim(),
        subject: draft.subject.trim() || undefined,
        note: draft.note.trim() || undefined,
        template: cvTemplate,
        confirmRecipientMismatch: draft.confirmMismatch,
      });
      setSent(true);
      setDialogOpen(false);
      setMismatchRequired(false);
    } catch (cause) {
      if (errorCode(cause) === "recipient_domain_mismatch") setMismatchRequired(true);
      setSendError(describeFailure(cause, "Invio non riuscito. Riprova."));
    } finally {
      setSending(false);
    }
  }

  const senderEmail = user?.email ?? "";
  const senderName = user?.fullName?.trim() || senderEmail;
  const recipientDomainMatch =
    contact?.emails.find(
      (entry) => entry.address.toLowerCase() === recipient.trim().toLowerCase(),
    )?.domainMatches ?? null;
  const sendAttachments = [
    { label: "CV adattato", filename: `CV-${jobId || "applyme"}-${cvTemplate}.pdf` },
    { label: "Lettera di presentazione", filename: `lettera-${jobId || "applyme"}.pdf` },
  ];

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
            <div className="flex flex-col items-center gap-2">
              <Button
                onClick={() => void generateLetter()}
                disabled={generating || !usageAllows(usage, "letter")}
                data-testid="letter-generate"
              >
                {generating ? "Generazione in corso…" : "Genera lettera"}
              </Button>
              <UsageHint usage={usage} kind="letter" />
            </div>
          }
        />
        <div className="mt-4">
          <UsageBlockedNote usage={usage} kind="letter" />
        </div>

        <ComingSoonTools className="mt-4" />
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

      <div className="mb-5">
        <Note tone="info" title="Generata con AI: rileggila tutta prima di approvare">
          Il modello scrive a partire dal CV approvato e dall&apos;annuncio, ma può sbagliare
          nomi, ruoli o tono. Correggi il testo: solo dopo la tua approvazione può essere
          allegato a un invio.
        </Note>
      </div>

      {letter.warnings && letter.warnings.length > 0 ? (
        <div className="mb-5">
          <Note title="Avvisi sulla lettera">{letter.warnings.join(" ")}</Note>
        </div>
      ) : null}

      {actionError ? (
        <div className="mb-5 space-y-3">
          <RateLimitNote message={actionError} />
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
            data-testid="letter-text"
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
              disabled={generating || !usageAllows(usage, "letter")}
            >
              {generating ? "Generazione…" : "Rigenera proposta"}
            </Button>
            <Button
              variant="ghost"
              onClick={() => void approveLetter()}
              disabled={text.trim().length < 80 || approving || letter.status === "approved"}
              data-testid="letter-approve"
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
            <label className="flex items-center gap-2 text-[12px] text-ink-soft">
              <span>CV</span>
              <select
                value={cvTemplate}
                onChange={(event) =>
                  setCvTemplate(event.target.value === "classic" ? "classic" : "modern")
                }
                aria-label="Stile del CV in PDF"
                className="h-9 rounded-lg border border-rule-strong bg-surface px-2 text-sm text-ink"
              >
                <option value="modern">Moderno (colore e foto)</option>
                <option value="classic">Classico (monocromatico)</option>
              </select>
            </label>
            <Button
              variant="ghost"
              onClick={() => void downloadCv()}
              disabled={downloadingCv || !approvedVersion}
            >
              <Download size={15} aria-hidden />
              {downloadingCv ? "Preparo il CV…" : "Scarica CV in PDF"}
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
            {ready ? (
              <div className="rounded-xl border border-rule bg-surface px-4 py-3">
                <p className="text-[13px] leading-relaxed text-ink-soft">
                  Prima di inviare puoi esercitarti: quattro domande sull&apos;azienda e sulle
                  competenze del tuo CV, con un commento su ogni risposta.
                </p>
                <Link
                  to={`/esercitati/${jobId}`}
                  className="mt-2 inline-flex items-center gap-1.5 text-[13px] font-semibold text-ink underline underline-offset-4 hover:text-pop"
                >
                  Esercitati su questo annuncio <ArrowRight size={14} aria-hidden />
                </Link>
              </div>
            ) : null}
          </div>

          <p className="mt-5 text-[12px] leading-relaxed text-ink-soft">
            La generazione automatica userà il CV approvato e i requisiti dell'annuncio. Il testo
            resta sempre modificabile.
          </p>
          <div className="mt-2">
            <FeedbackButton
              page={`/lettera/${jobId}`}
              jobId={jobId}
              compact
              label="Questa lettera è sbagliata"
            />
          </div>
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
              La mail parte da ApplyMe a tuo nome: il destinatario vede{" "}
              <strong className="font-semibold text-ink">{senderName || "il tuo nome"}</strong>{" "}
              come mittente e le risposte arrivano alla tua email confermata. Alleghiamo il CV
              adattato approvato e questa lettera in PDF. Prima dell&apos;invio ti mostriamo un
              riepilogo con oggetto, nota e allegati.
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
                onClick={openSendDialog}
                disabled={
                  sending || recipient.trim().length < 3 || !usageAllows(usage, "send")
                }
                data-testid="send-open"
              >
                <Mail size={15} aria-hidden />
                Rivedi e invia
              </Button>
            </div>
            {contact && contact.emails.length > 0 ? (
              <div className="mt-3 flex flex-wrap items-center gap-2 text-[12px] text-ink-soft">
                <span>{contact.notice}</span>
                {contact.emails.map(({ address, domainMatches }) => (
                  <button
                    key={address}
                    type="button"
                    onClick={() => {
                      setRecipient(address);
                      setSent(false);
                      setSendError(null);
                      setMismatchRequired(false);
                    }}
                    className={
                      domainMatches === false
                        ? "rounded-full border border-alert/50 bg-alert-soft/50 px-2.5 py-1 font-medium text-ink transition hover:border-alert"
                        : "rounded-full border border-rule-strong px-2.5 py-1 font-medium text-ink transition hover:border-pop hover:text-pop"
                    }
                    title={
                      domainMatches === false
                        ? "Dominio diverso da quello dell'annuncio: verifica prima di inviare"
                        : undefined
                    }
                  >
                    {address}
                    {domainMatches === false ? " · dominio diverso" : ""}
                  </button>
                ))}
              </div>
            ) : contact?.applyUrl ? (
              <p className="mt-3 text-[12px] text-ink-soft">
                {contact.notice}{" "}
                <a
                  href={contact.applyUrl}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 font-medium underline underline-offset-4"
                >
                  Apri il form sul sito
                  <ExternalLink size={12} aria-hidden />
                </a>
              </p>
            ) : contact ? (
              <p className="mt-3 text-[12px] text-ink-soft">{contact.notice}</p>
            ) : null}
            <p className="mt-2 text-[12px] text-ink-soft">
              Allegati: CV adattato approvato e lettera di presentazione, entrambi in PDF.
            </p>
            <div className="mt-2 space-y-2">
              <UsageHint usage={usage} kind="send" />
              <UsageBlockedNote usage={usage} kind="send" />
            </div>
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

            <SendDialog
              open={dialogOpen}
              onClose={() => setDialogOpen(false)}
              onSend={(draft) => void performSend(draft)}
              senderName={senderName}
              senderEmail={senderEmail}
              recipient={recipient.trim()}
              domainMatches={recipientDomainMatch}
              jobTitle={job?.title ?? "Annuncio"}
              company={job?.company ?? ""}
              attachments={sendAttachments}
              sending={sending}
              error={sendError}
              mismatchRequired={mismatchRequired}
            />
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
