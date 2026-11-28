import { useEffect, useRef, useState } from "react";
import { AlertTriangle, Paperclip } from "lucide-react";
import { Button } from "./Button";
import { Note } from "./Note";

export interface SendDraft {
  subject: string;
  note: string;
  confirmMismatch: boolean;
}

interface SendDialogProps {
  open: boolean;
  onClose: () => void;
  onSend: (draft: SendDraft) => void;
  senderName: string;
  senderEmail: string;
  recipient: string;
  /** true = il dominio combacia, false = non combacia, null = non verificato. */
  domainMatches: boolean | null;
  jobTitle: string;
  company: string;
  attachments: { label: string; filename: string }[];
  sending: boolean;
  error: string | null;
  /** Il backend ha risposto `recipient_domain_mismatch`: la conferma serve ora. */
  mismatchRequired: boolean;
}

const MAX_SUBJECT = 150;
const MAX_NOTE = 1000;

/**
 * Riepilogo prima dell'invio: chi firma la mail, a chi arriva, oggetto, nota e
 * allegati. Nulla parte da qui senza un secondo comando esplicito, e se il
 * dominio del destinatario non è quello dell'annuncio serve una conferma
 * separata: così un indirizzo sbagliato non manda il CV a uno sconosciuto.
 */
export function SendDialog({
  open,
  onClose,
  onSend,
  senderName,
  senderEmail,
  recipient,
  domainMatches,
  jobTitle,
  company,
  attachments,
  sending,
  error,
  mismatchRequired,
}: SendDialogProps) {
  const [subject, setSubject] = useState("");
  const [note, setNote] = useState("");
  const [checked, setChecked] = useState(false);
  const dialogRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    setSubject(`Candidatura: ${jobTitle}`);
    setNote("");
    setChecked(false);
    dialogRef.current?.focus();
  }, [open, jobTitle]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !sending) onClose();
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [open, onClose, sending]);

  if (!open) return null;

  const domain = recipient.includes("@") ? recipient.split("@")[1]?.toLowerCase() : "";
  const mismatch = domainMatches === false;
  const needsConfirmation = mismatch || mismatchRequired;

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-ink/55 p-3 sm:items-center sm:p-6">
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="send-dialog-title"
        tabIndex={-1}
        data-testid="send-dialog"
        className="max-h-[92dvh] w-full max-w-[560px] overflow-y-auto rounded-2xl border border-rule bg-paper p-5 shadow-xl outline-none sm:p-6"
      >
        <h2 id="send-dialog-title" className="text-[20px] leading-snug">
          Controlla prima di inviare
        </h2>
        <p className="mt-1 text-[13px] leading-relaxed text-ink-soft">
          È l&apos;ultimo passaggio: nulla parte senza questo clic.
        </p>

        <dl className="mt-4 space-y-2.5 rounded-xl border border-rule bg-surface p-4 text-[13px]">
          <div className="flex flex-wrap gap-x-2">
            <dt className="font-medium text-ink">Da:</dt>
            <dd className="text-ink-soft">
              {senderName || "Il tuo nome"} via ApplyMe
            </dd>
          </div>
          <div className="flex flex-wrap gap-x-2">
            <dt className="font-medium text-ink">Rispondi a:</dt>
            <dd className="break-all text-ink-soft">{senderEmail || "email dell'account"}</dd>
          </div>
          <div className="flex flex-wrap gap-x-2">
            <dt className="font-medium text-ink">A:</dt>
            <dd className="break-all text-ink-soft" data-testid="send-recipient">
              {recipient}
              {domain ? <span className="text-ink-soft/80"> (dominio {domain})</span> : null}
            </dd>
          </div>
          <div className="flex flex-wrap gap-x-2">
            <dt className="font-medium text-ink">Posizione:</dt>
            <dd className="text-ink-soft">
              {jobTitle}
              {company ? ` · ${company}` : ""}
            </dd>
          </div>
        </dl>

        <div className="mt-4">
          <label htmlFor="send-subject" className="block text-[12px] font-medium text-ink">
            Oggetto (facoltativo, max {MAX_SUBJECT})
          </label>
          <input
            id="send-subject"
            value={subject}
            maxLength={MAX_SUBJECT}
            onChange={(event) => setSubject(event.target.value)}
            data-testid="send-subject"
            className="mt-1.5 h-10 w-full rounded-lg border border-rule-strong bg-surface px-3 text-sm focus:border-pop focus:ring-2 focus:ring-pop/15"
          />
        </div>

        <div className="mt-3">
          <label htmlFor="send-note" className="block text-[12px] font-medium text-ink">
            Nota per il destinatario (facoltativa, max {MAX_NOTE})
          </label>
          <textarea
            id="send-note"
            value={note}
            maxLength={MAX_NOTE}
            onChange={(event) => setNote(event.target.value)}
            data-testid="send-note"
            className="mt-1.5 min-h-[84px] w-full rounded-lg border border-rule-strong bg-surface p-3 text-sm focus:border-pop focus:ring-2 focus:ring-pop/15"
          />
          <p className="mt-1 text-[11.5px] text-ink-soft">
            La nota viene aggiunta alla mail, non alla lettera allegata.
          </p>
        </div>

        <div className="mt-4 rounded-xl border border-rule bg-surface p-3">
          <p className="flex items-center gap-2 text-[12px] font-medium text-ink">
            <Paperclip size={14} aria-hidden />
            Allegati
          </p>
          <ul className="mt-1.5 space-y-1 text-[12.5px] text-ink-soft">
            {attachments.map((attachment) => (
              <li key={attachment.filename} className="break-all">
                {attachment.label} — {attachment.filename}
              </li>
            ))}
          </ul>
        </div>

        {needsConfirmation ? (
          <div
            className="mt-4 rounded-xl border border-alert/40 bg-alert-soft/60 p-4"
            data-testid="send-mismatch"
          >
            <p className="flex items-center gap-2 text-[13px] font-semibold text-ink">
              <AlertTriangle size={15} className="text-alert" aria-hidden />
              Il dominio di {domain || "questo indirizzo"} non è quello dell&apos;annuncio
            </p>
            <p className="mt-1 text-[12.5px] leading-relaxed text-ink-soft">
              Potrebbe essere un indirizzo di un&apos;agenzia, di un ATS o un errore di
              battitura. Controlla l&apos;annuncio originale: se l&apos;indirizzo è giusto,
              confermalo qui sotto.
            </p>
            <label className="mt-3 flex items-start gap-2 text-[13px] text-ink">
              <input
                type="checkbox"
                checked={checked}
                onChange={(event) => setChecked(event.target.checked)}
                data-testid="send-mismatch-confirm"
                className="mt-0.5 size-4 shrink-0 rounded border-rule-strong accent-pop"
              />
              <span>Ho verificato l&apos;indirizzo sull&apos;annuncio originale</span>
            </label>
          </div>
        ) : null}

        {error ? (
          <div className="mt-4" data-testid="send-error">
            <Note tone="error" title="Invio non riuscito">
              {error}
            </Note>
          </div>
        ) : null}

        <div className="mt-5 flex flex-wrap items-center justify-end gap-2">
          <Button variant="ghost" onClick={onClose} disabled={sending}>
            Annulla
          </Button>
          <Button
            onClick={() => onSend({ subject, note, confirmMismatch: checked })}
            disabled={sending || recipient.trim().length < 3 || (needsConfirmation && !checked)}
            data-testid="send-confirm"
          >
            {sending ? "Invio…" : "Invia candidatura"}
          </Button>
        </div>
        <p className="mt-2 text-right text-[11.5px] text-ink-soft">
          CV e lettera restano salvati anche se l&apos;invio non riesce.
        </p>
      </div>
    </div>
  );
}
