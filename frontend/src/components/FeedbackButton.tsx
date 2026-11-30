import { useEffect, useRef, useState } from "react";
import { MessageSquarePlus, X } from "lucide-react";
import { api } from "../lib/api";
import { describeFailure } from "../lib/errors";
import { Button } from "./Button";
import { Note } from "./Note";

/**
 * Segnalazione in-app. Invia solo il testo scritto, la pagina e l'id
 * dell'annuncio quando esiste: nessun contenuto del CV o della lettera.
 */
export function FeedbackButton({
  page,
  jobId,
  label = "Segnala un problema o un suggerimento",
  compact = false,
}: {
  page: string;
  jobId?: string;
  label?: string;
  compact?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const [message, setMessage] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sent, setSent] = useState(false);
  const panelRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    panelRef.current?.querySelector<HTMLElement>("textarea, button")?.focus();
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        setOpen(false);
      }
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [open]);

  async function submit() {
    if (message.trim().length < 3) return;
    setSending(true);
    setError(null);
    try {
      await api.sendFeedback({ page, jobId, message: message.trim() });
      setSent(true);
      setMessage("");
    } catch (cause) {
      setError(describeFailure(cause, "Invio non riuscito. Riprova più tardi."));
    } finally {
      setSending(false);
    }
  }

  function close() {
    setOpen(false);
    setSent(false);
    setError(null);
  }

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className={
          compact
            ? "inline-flex items-center gap-1.5 text-[12px] text-ink-soft underline underline-offset-4 hover:text-ink"
            : "inline-flex items-center gap-2 text-[12.5px] text-ink-soft underline underline-offset-4 hover:text-ink"
        }
      >
        <MessageSquarePlus size={compact ? 13 : 15} aria-hidden />
        {label}
      </button>

      {open ? (
        <div className="fixed inset-0 z-50 flex items-end justify-center bg-ink/55 p-0 sm:items-center sm:p-6">
          <div
            ref={panelRef}
            role="dialog"
            aria-modal="true"
            aria-labelledby="feedback-title"
            className="w-full max-w-[520px] rounded-t-2xl bg-surface p-5 shadow-xl sm:rounded-2xl sm:p-6"
          >
            <div className="flex items-start justify-between gap-4">
              <h2 id="feedback-title" className="text-[20px] font-bold tracking-tight text-ink">
                Segnala un problema
              </h2>
              <button
                type="button"
                onClick={close}
                aria-label="Chiudi la segnalazione"
                className="inline-flex size-9 items-center justify-center rounded-lg border border-rule text-ink-soft"
              >
                <X size={15} aria-hidden />
              </button>
            </div>

            {sent ? (
              <div className="mt-4 space-y-4">
                <Note tone="success" title="Segnalazione inviata">
                  Grazie: l&apos;abbiamo registrata. Non riceverai una risposta automatica, ma la
                  leggiamo.
                </Note>
                <Button variant="secondary" onClick={close}>
                  Chiudi
                </Button>
              </div>
            ) : (
              <div className="mt-4 space-y-3">
                <p className="text-[13px] leading-relaxed text-ink-soft">
                  Descrivi cosa non funziona o cosa miglioreresti. Non serve allegare il CV: la
                  segnalazione contiene solo questo testo, la pagina
                  {jobId ? " e l'identificativo dell'annuncio" : ""}.
                </p>
                <label
                  htmlFor="feedback-message"
                  className="block text-[12px] font-medium text-ink"
                >
                  Il tuo messaggio
                </label>
                <textarea
                  id="feedback-message"
                  value={message}
                  onChange={(event) => setMessage(event.target.value)}
                  maxLength={2000}
                  rows={5}
                  className="w-full rounded-xl border border-rule-strong bg-surface p-3 text-sm text-ink focus:border-pop focus:ring-2 focus:ring-pop/15"
                  placeholder="Es. Il punteggio non considera le lingue che conosco."
                />
                <p className="text-[11px] text-ink-soft">{message.length}/2000 caratteri</p>
                {error ? (
                  <Note tone="error" title="Segnalazione non inviata">
                    {error}
                  </Note>
                ) : null}
                <div className="flex flex-wrap gap-3">
                  <Button
                    onClick={() => void submit()}
                    disabled={sending || message.trim().length < 3}
                  >
                    {sending ? "Invio…" : "Invia segnalazione"}
                  </Button>
                  <Button variant="ghost" onClick={close}>
                    Annulla
                  </Button>
                </div>
              </div>
            )}
          </div>
        </div>
      ) : null}
    </>
  );
}
