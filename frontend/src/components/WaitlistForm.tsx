import { useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { Button } from "./Button";
import { Note } from "./Note";
import { api } from "../lib/api";
import { describeFailure } from "../lib/errors";
import { LEGAL_VERSION } from "../lib/legal";

type Status = "idle" | "sending" | "done" | "error";

/**
 * Iscrizione facoltativa alla lista d'attesa.
 *
 * Il consenso non è preselezionato e senza consenso il backend risponde 422:
 * qui il pulsante resta disattivato, così non si invia nulla per sbaglio.
 * L'email è l'unico dato raccolto, oltre alla versione dei termini accettata.
 */
export function WaitlistForm() {
  const [email, setEmail] = useState("");
  const [consent, setConsent] = useState(false);
  const [status, setStatus] = useState<Status>("idle");
  const [error, setError] = useState<string | null>(null);
  const inFlight = useRef(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (inFlight.current || !consent) return;
    inFlight.current = true;
    setStatus("sending");
    setError(null);
    try {
      await api.joinWaitlist({
        email: email.trim(),
        consent,
        termsVersion: LEGAL_VERSION,
      });
      setStatus("done");
      setEmail("");
      setConsent(false);
    } catch (cause) {
      setStatus("error");
      setError(describeFailure(cause, "Non è stato possibile iscriverti. Riprova tra poco."));
    } finally {
      inFlight.current = false;
    }
  }

  if (status === "done") {
    return (
      <div data-testid="waitlist-success">
        <Note tone="success" title="Iscrizione registrata">
          Ti scriveremo solo per novità importanti su ApplyMe. Se cambi idea, rispondi
          all&apos;email o scrivici: cancelliamo l&apos;indirizzo.
        </Note>
      </div>
    );
  }

  return (
    <form
      onSubmit={(event) => void submit(event)}
      aria-labelledby="waitlist-title"
      data-testid="waitlist-form"
      className="rounded-2xl border border-rule bg-surface p-5"
    >
      <h2 id="waitlist-title" className="!mt-0 !text-[15px] !font-semibold text-ink">
        Resta aggiornato (facoltativo)
      </h2>
      <p id="waitlist-help" className="mt-1.5 max-w-[62ch] text-[13px] leading-relaxed text-ink-soft">
        Se vuoi essere avvisato quando la beta cambia — piano Pro, nuove fonti di annunci —
        lascia qui la tua email. Non serve per creare un account: l&apos;account lo apri
        quando vuoi dalla pagina di registrazione.
      </p>

      <div className="mt-4 flex max-w-xl flex-col gap-2 sm:flex-row">
        <div className="flex-1">
          <label htmlFor="waitlist-email" className="block text-[12px] font-medium text-ink">
            Email
          </label>
          <input
            id="waitlist-email"
            type="email"
            required
            autoComplete="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            aria-describedby="waitlist-help"
            data-testid="waitlist-email"
            placeholder="nome@esempio.it"
            className="mt-1.5 h-10 w-full rounded-lg border border-rule-strong bg-paper px-3 text-sm placeholder:text-ink-soft/60 focus:border-pop focus:ring-2 focus:ring-pop/15"
          />
        </div>
        <Button
          type="submit"
          className="sm:mt-[22px] sm:h-10"
          disabled={status === "sending" || !consent || email.trim().length < 5}
          data-testid="waitlist-submit"
        >
          {status === "sending" ? "Iscrizione…" : "Iscrivimi"}
        </Button>
      </div>

      <div className="mt-3 flex items-start gap-2.5">
        <input
          id="waitlist-consent"
          type="checkbox"
          checked={consent}
          onChange={(event) => setConsent(event.target.checked)}
          data-testid="waitlist-consent"
          className="mt-0.5 size-4 shrink-0 rounded border-rule-strong accent-pop"
        />
        <label htmlFor="waitlist-consent" className="text-[12.5px] leading-relaxed text-ink-soft">
          Acconsento a ricevere un&apos;email informativa su ApplyMe all&apos;indirizzo che ho
          indicato. Posso revocare il consenso in qualsiasi momento. Ho letto l&apos;
          <Link to="/privacy" className="text-ink underline underline-offset-4">
            informativa privacy
          </Link>
          .
        </label>
      </div>

      <div className="mt-3" aria-live="polite">
        {status === "error" && error ? (
          <div data-testid="waitlist-error">
            <Note tone="error" title="Iscrizione non riuscita">
              {error}
            </Note>
          </div>
        ) : null}
        {status !== "error" && !consent ? (
          <p className="text-[12px] text-ink-soft">
            Il pulsante si attiva dopo aver spuntato il consenso.
          </p>
        ) : null}
      </div>
    </form>
  );
}
