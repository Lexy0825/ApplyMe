import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Download, ShieldCheck, Trash2 } from "lucide-react";
import { Button, buttonClass } from "../components/Button";
import { FeedbackButton } from "../components/FeedbackButton";
import { Note } from "../components/Note";
import { PageHeader } from "../components/PageHeader";
import { RateLimitNote } from "../components/RateLimitNote";
import { ComingSoonTools } from "../components/ComingSoon";
import { UsagePanel } from "../components/UsageMeter";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { describeFailure, errorCode, errorDetails } from "../lib/errors";
import { readSession } from "../lib/session";
import useAsync from "../lib/useAsync";
import { resetTour, TOUR_RESTART_EVENT } from "../lib/visitor";

const legalLinks = [
  { to: "/privacy", label: "Informativa privacy" },
  { to: "/termini", label: "Termini di servizio" },
  { to: "/cookie", label: "Cookie policy" },
  { to: "/ai-act", label: "Trasparenza AI" },
];

const CONFIRM_WORD = "ELIMINA";

interface PurgeFailure {
  step: string;
  reason: string;
}

/** Nomi leggibili dei passi che il backend riporta in `errors[].step`. */
function stepLabel(step: string): string {
  if (step.startsWith("table:")) {
    return `Dati nella tabella «${step.slice("table:".length)}»`;
  }
  if (step === "storage") return "File caricati (CV e PDF)";
  if (step === "auth") return "Account di accesso";
  return step;
}

/** Estrae l'elenco dei passi falliti da un 502 `purge_incomplete`. */
function parsePurgeFailures(cause: unknown): PurgeFailure[] {
  const raw = errorDetails(cause)?.errors;
  if (!Array.isArray(raw)) return [];
  return raw.flatMap((entry) => {
    if (typeof entry !== "object" || entry === null) return [];
    const row = entry as { step?: unknown; reason?: unknown };
    return [
      {
        step: typeof row.step === "string" ? row.step : "sconosciuto",
        reason: typeof row.reason === "string" ? row.reason : "errore",
      },
    ];
  });
}

export default function Impostazioni() {
  const { signOut } = useAuth();
  const navigate = useNavigate();
  const email = readSession()?.user.email ?? "";
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<unknown>(null);
  const [exportDone, setExportDone] = useState(false);
  const [purgeOpen, setPurgeOpen] = useState(false);
  const [confirmText, setConfirmText] = useState("");
  const [purging, setPurging] = useState(false);
  const [purgeError, setPurgeError] = useState<unknown>(null);
  const [purgeFailures, setPurgeFailures] = useState<PurgeFailure[]>([]);
  const usage = useAsync("usage:settings", () => api.getUsage());

  async function exportData() {
    setExporting(true);
    setExportError(null);
    setExportDone(false);
    try {
      await api.exportMyData();
      setExportDone(true);
    } catch (cause) {
      setExportError(cause);
    } finally {
      setExporting(false);
    }
  }

  async function purge() {
    if (confirmText.trim().toUpperCase() !== CONFIRM_WORD) return;
    setPurging(true);
    setPurgeError(null);
    setPurgeFailures([]);
    try {
      const result = await api.purgeAccount();
      if (!result.ok || !result.accountDeleted) {
        // Il backend non ha confermato: l'account esiste ancora, quindi non si
        // esce e si mostra cosa manca.
        setPurgeFailures(
          result.ok
            ? [{ step: "auth", reason: "account non confermato come eliminato" }]
            : [],
        );
        setPurging(false);
        return;
      }
      // Solo qui l'account non esiste più: la sessione locale va chiusa.
      await signOut();
      navigate("/accedi", { replace: true, state: { deleted: true } });
    } catch (cause) {
      if (errorCode(cause) === "purge_incomplete") {
        // Nessun logout: la sessione serve proprio a riprovare.
        setPurgeFailures(parsePurgeFailures(cause));
      } else {
        setPurgeError(cause);
      }
      setPurging(false);
    }
  }

  return (
    <>
      <div data-tour="settings">
        <PageHeader
          title="Impostazioni"
          description="Account, dati personali e documenti del servizio."
        />
      </div>

      <div className="space-y-10">
        <section aria-labelledby="account-title" className="border-b border-rule pb-8">
          <h2 id="account-title" className="text-[20px]">
            Il tuo account
          </h2>
          <p className="mt-2 text-sm leading-relaxed text-ink-soft">
            {email ? (
              <>
                Hai effettuato l&apos;accesso come{" "}
                <strong className="font-semibold text-ink">{email}</strong>.
              </>
            ) : (
              "Account attivo."
            )}{" "}
            Profilo, CV e candidature si gestiscono dalle rispettive sezioni.
          </p>
          <div className="mt-4 flex flex-wrap gap-3">
            <Link to="/profilo" className={buttonClass({ variant: "secondary" })}>
              Vai al profilo
            </Link>
            <Link to="/cv" className={buttonClass({ variant: "secondary" })}>
              CV e versioni
            </Link>
          </div>
        </section>

        <section aria-labelledby="usage-title-wrapper" className="border-b border-rule pb-8">
          <UsagePanel usage={usage.data} loading={usage.loading} error={usage.error} />
          <ComingSoonTools className="mt-5" />
        </section>

        <section aria-labelledby="privacy-title">
          <h2 id="privacy-title" className="text-[20px]">
            Privacy e dati
          </h2>
          <p className="mt-2 max-w-[68ch] text-sm leading-relaxed text-ink-soft">
            Puoi portarti via tutto e puoi cancellare tutto, senza scrivere all&apos;assistenza.
            L&apos;esportazione contiene profilo, CV, versioni, lettere, candidature e le
            segnalazioni che hai inviato.
          </p>

          <div className="mt-6 rounded-2xl border border-rule bg-surface p-5">
            <h3 className="text-[16px] font-semibold text-ink">Esporta i miei dati</h3>
            <p className="mt-1 max-w-[62ch] text-[13px] leading-relaxed text-ink-soft">
              Scarica un file JSON con i dati conservati sul tuo account. Non contiene le
              credenziali né i token di sessione.
            </p>
            <Button
              variant="secondary"
              className="mt-4"
              onClick={() => void exportData()}
              disabled={exporting}
            >
              <Download size={15} aria-hidden />
              {exporting ? "Preparo l'export…" : "Esporta i miei dati"}
            </Button>
            {exportDone ? (
              <div className="mt-4">
                <Note tone="success" title="Export pronto">
                  Il download è partito. Se il browser l&apos;ha bloccato, controlla i download
                  recenti o riprova.
                </Note>
              </div>
            ) : null}
            {exportError ? (
              <div className="mt-4 space-y-3">
                <RateLimitNote cause={exportError} />
                <Note tone="error" title="Export non riuscito">
                  {describeFailure(exportError, "Non è stato possibile preparare l'export.")}
                </Note>
              </div>
            ) : null}
          </div>

          <div className="mt-4 rounded-2xl border border-alert/40 bg-alert-soft/40 p-5">
            <h3 className="text-[16px] font-semibold text-ink">Elimina account e dati</h3>
            <p className="mt-1 max-w-[62ch] text-[13px] leading-relaxed text-ink-soft">
              Cancella profilo, CV e relative versioni, lettere, candidature, segnalazioni e
              l&apos;account di accesso. <strong className="font-semibold text-ink">Non è
              reversibile</strong> e non potrai più accedere con questa email.
            </p>

            {purgeOpen ? (
              <div className="mt-4 space-y-3 border-t border-alert/30 pt-4">
                <label htmlFor="purge-confirm" className="block text-[12px] font-medium text-ink">
                  Per confermare, scrivi {CONFIRM_WORD}
                </label>
                <input
                  id="purge-confirm"
                  value={confirmText}
                  onChange={(event) => setConfirmText(event.target.value)}
                  autoComplete="off"
                  className="h-10 w-full max-w-[220px] rounded-lg border border-rule-strong bg-surface px-3 text-sm uppercase tracking-widest text-ink focus:border-alert focus:ring-2 focus:ring-alert/20"
                  placeholder={CONFIRM_WORD}
                />
                {purgeError ? (
                  <div className="space-y-3">
                    <RateLimitNote cause={purgeError} />
                    <Note tone="error" title="Cancellazione non riuscita">
                      {describeFailure(
                        purgeError,
                        "Non è stato possibile completare la cancellazione. Riprova.",
                      )}
                    </Note>
                  </div>
                ) : null}
                {purgeFailures.length > 0 ? (
                  <div
                    className="space-y-3"
                    role="alert"
                    data-testid="purge-incomplete"
                  >
                    <Note tone="error" title="Cancellazione non completata">
                      Non abbiamo cancellato tutto, quindi <strong>l&apos;account è
                      ancora attivo e non sei stato disconnesso</strong>. Nessun dato è
                      andato perso: riprova. Se il problema continua, scrivici dal
                      pulsante «Segnala un problema».
                    </Note>
                    <ul className="list-disc space-y-1 pl-5 text-[13px] text-ink-soft">
                      {purgeFailures.map((failure) => (
                        <li key={`${failure.step}-${failure.reason}`}>
                          <strong className="font-semibold text-ink">
                            {stepLabel(failure.step)}
                          </strong>
                          {": non rimosso ("}
                          {failure.reason}
                          {")"}
                        </li>
                      ))}
                    </ul>
                    <Button
                      variant="secondary"
                      onClick={() => void purge()}
                      disabled={purging || confirmText.trim().toUpperCase() !== CONFIRM_WORD}
                      data-testid="purge-retry"
                    >
                      {purging ? "Nuovo tentativo…" : "Riprova la cancellazione"}
                    </Button>
                  </div>
                ) : null}
                <div className="flex flex-wrap gap-3">
                  <Button
                    variant="primary"
                    className="bg-alert hover:bg-alert/90"
                    onClick={() => void purge()}
                    disabled={purging || confirmText.trim().toUpperCase() !== CONFIRM_WORD}
                  >
                    <Trash2 size={15} aria-hidden />
                    {purging ? "Cancellazione…" : "Elimina definitivamente"}
                  </Button>
                  <Button
                    variant="ghost"
                    onClick={() => {
                      setPurgeOpen(false);
                      setConfirmText("");
                      setPurgeError(null);
                      setPurgeFailures([]);
                    }}
                    disabled={purging}
                  >
                    Annulla
                  </Button>
                </div>
              </div>
            ) : (
              <Button
                variant="secondary"
                className="mt-4 border-alert/50 text-alert"
                onClick={() => setPurgeOpen(true)}
              >
                <Trash2 size={15} aria-hidden />
                Elimina account e dati
              </Button>
            )}
          </div>
        </section>

        <section aria-labelledby="service-title" className="border-t border-rule pt-8">
          <h2 id="service-title" className="text-[20px]">
            Come lavora ApplyMe
          </h2>
          <ul className="mt-3 space-y-2 text-sm leading-relaxed text-ink-soft">
            <li className="flex gap-2">
              <ShieldCheck size={16} className="mt-0.5 shrink-0 text-verified" aria-hidden />
              Nessuna candidatura parte da sola: servono CV approvato, lettera approvata e un tuo
              clic.
            </li>
            <li className="flex gap-2">
              <ShieldCheck size={16} className="mt-0.5 shrink-0 text-verified" aria-hidden />
              Nessun login automatico su portali terzi, nessun CAPTCHA aggirato, nessuna rotazione
              di proxy.
            </li>
            <li className="flex gap-2">
              <ShieldCheck size={16} className="mt-0.5 shrink-0 text-verified" aria-hidden />
              Ogni annuncio conserva il link alla fonte originale; le fonti senza chiave sono
              Jobicy, Remotive e inPA.
            </li>
            <li className="flex gap-2">
              <ShieldCheck size={16} className="mt-0.5 shrink-0 text-verified" aria-hidden />
              Il punteggio di affinità è deterministico e spiegato: nessun modello decide al posto
              tuo.
            </li>
          </ul>
        </section>

        <section aria-labelledby="tour-title" className="border-t border-rule pt-8">
          <h2 id="tour-title" className="text-[20px]">
            Percorso guidato
          </h2>
          <p className="mt-2 max-w-[62ch] text-sm leading-relaxed text-ink-soft">
            Rivedi le indicazioni su profilo, ricerca, CV e candidature. Puoi saltarle in qualsiasi
            momento.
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

        <section aria-labelledby="legal-title" className="border-t border-rule pt-8">
          <h2 id="legal-title" className="text-[20px]">
            Documenti e assistenza
          </h2>
          <ul className="mt-4 flex flex-wrap gap-x-6 gap-y-2 text-[13px]">
            {legalLinks.map((link) => (
              <li key={link.to}>
                <Link
                  to={link.to}
                  className="text-ink-soft underline underline-offset-4 hover:text-ink"
                >
                  {link.label}
                </Link>
              </li>
            ))}
          </ul>
          <div className="mt-5">
            <FeedbackButton page="/impostazioni" />
          </div>
        </section>
      </div>
    </>
  );
}
