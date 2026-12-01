import { useState } from "react";
import { Link } from "react-router-dom";
import { ApplicationStatusBadge, applicationLabels } from "../components/Badge";
import { buttonClass } from "../components/Button";
import { EmptyState } from "../components/EmptyState";
import { Note } from "../components/Note";
import { PageHeader } from "../components/PageHeader";
import { SkeletonRows } from "../components/Skeleton";
import { api } from "../lib/api";
import { REVIEW_ENABLED } from "../lib/flags";
import { formatDate } from "../lib/format";
import { readSession } from "../lib/session";
import useAsync from "../lib/useAsync";
import type { Application, ApplicationStatus } from "../types";

const statusOptions = Object.keys(applicationLabels) as ApplicationStatus[];

const actorLabels = {
  user: "Tu",
  agent: "Agente",
  system: "Sistema",
} as const;

export default function Applicazioni() {
  const { data, loading, error } = useAsync("applications", () => api.listApplications());
  const [reviewState, setReviewState] = useState<
    Record<string, { status: "requested"; at: string }>
  >({});
  const [reviewPending, setReviewPending] = useState<string | null>(null);
  const [reviewMessage, setReviewMessage] = useState<string | null>(null);
  const [updated, setUpdated] = useState<Record<string, Application>>({});
  const [statusPending, setStatusPending] = useState<string | null>(null);
  const [statusError, setStatusError] = useState<string | null>(null);

  // `useAsync` non espone un reload: le modifiche di stato vivono qui sopra
  // alla lista caricata, senza perdere gli eventi appena registrati.
  const applications = (data ?? []).map((application) => ({
    ...application,
    ...(updated[application.id] ?? {}),
  }));

  async function changeStatus(application: Application, status: ApplicationStatus) {
    if (status === application.status) return;
    setStatusPending(application.id);
    setStatusError(null);
    try {
      const next = await api.updateApplication(application.id, status);
      setUpdated((current) => ({ ...current, [application.id]: next }));
    } catch (cause) {
      setStatusError(
        cause instanceof Error ? cause.message : "Non è stato possibile aggiornare lo stato.",
      );
    } finally {
      setStatusPending(null);
    }
  }

  const isReviewRequested = (application: Application) =>
    application.reviewStatus === "requested" ||
    reviewState[application.id]?.status === "requested";

  async function askForReview(application: Application) {
    setReviewPending(application.id);
    setReviewMessage(null);
    try {
      const result = await api.requestReview(application.id, readSession()?.user.email);
      setReviewState((current) => ({
        ...current,
        [application.id]: { status: "requested", at: new Date().toISOString() },
      }));
      if (result.emailCode === "email_not_configured") {
        setReviewMessage(
          "Revisione registrata nell'app. L'invio email non è configurato: il revisore vedrà la richiesta nella cronologia.",
        );
      } else if (result.emailCode === "already_requested") {
        setReviewMessage("La revisione era già stata richiesta: nessun nuovo invio.");
      }
    } catch (cause) {
      setReviewMessage(
        cause instanceof Error ? cause.message : "Non è stato possibile chiedere la revisione.",
      );
    } finally {
      setReviewPending(null);
    }
  }

  const total = applications.length;
  const sent = applications.filter(
    (application) => application.status === "submitted_manually",
  ).length;
  const inProgress = applications.filter(
    (application) => application.status === "draft" || application.status === "ready",
  ).length;

  return (
    <>
      <PageHeader
        title="Applicazioni"
        description="Tieni sotto controllo le candidature e i prossimi passi."
        actions={
          <Link to="/ricerca" className={buttonClass({ variant: "secondary" })}>
            Cerca annunci
          </Link>
        }
      />

      {/* Contenitore sempre presente: il tour ha un target anche senza candidature. */}
      <div data-tour="applications">
        {error ? (
          <Note tone="error" title="Impossibile caricare le candidature">
            {error}
          </Note>
        ) : null}

        {!error ? (
          <div className="mb-6 flex flex-wrap gap-x-8 gap-y-2 border-y border-rule py-4 text-[13px]">
            <p>
              <span className="font-medium tabular-nums">{total}</span>{" "}
              <span className="text-ink-soft">in archivio</span>
            </p>
            <p>
              <span className="font-medium tabular-nums">{inProgress}</span>{" "}
              <span className="text-ink-soft">in lavorazione</span>
            </p>
            <p>
              <span className="font-medium tabular-nums">{sent}</span>{" "}
              <span className="text-ink-soft">
                {sent === 1 ? "inviata" : "inviate"}
              </span>
            </p>
          </div>
        ) : null}

        {reviewMessage ? (
          <div className="mb-4">
            <Note tone="info" title="Richiesta di revisione">
              {reviewMessage}
            </Note>
          </div>
        ) : null}

        {statusError ? (
          <div className="mb-4">
            <Note tone="error" title="Stato non aggiornato">
              {statusError}
            </Note>
          </div>
        ) : null}

        {loading ? (
          <SkeletonRows rows={4} />
        ) : applications.length > 0 ? (
          <div>
            {applications.map((application) => (
              <article key={application.id} className="my-3 rounded-2xl border border-rule bg-surface p-5 sm:p-6">
                <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between sm:gap-4">
                  <div className="min-w-0">
                    <h2 className="text-[20px] leading-snug">{application.role}</h2>
                    <p className="mt-1 text-sm text-ink-soft">{application.company}</p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2 sm:flex-col sm:items-end sm:gap-1">
                    <ApplicationStatusBadge status={application.status} />
                    <span className="text-[11px] text-ink-soft">
                      Aggiornata {formatDate(application.updatedAt)}
                    </span>
                  </div>
                </div>

                <p className="mt-3 max-w-[68ch] text-[13px] leading-relaxed text-ink-soft">
                  {application.nextAction}
                </p>

                <div className="mt-3 flex flex-wrap items-center gap-2 text-[12px]">
                  <label htmlFor={`status-${application.id}`} className="text-ink-soft">
                    Stato
                  </label>
                  <select
                    id={`status-${application.id}`}
                    value={application.status}
                    onChange={(event) =>
                      void changeStatus(application, event.target.value as ApplicationStatus)
                    }
                    disabled={statusPending === application.id}
                    className="h-9 rounded-lg border border-rule-strong bg-surface px-2 text-[12px] text-ink disabled:opacity-50"
                  >
                    {statusOptions.map((status) => (
                      <option key={status} value={status}>
                        {applicationLabels[status]}
                      </option>
                    ))}
                  </select>
                  {statusPending === application.id ? (
                    <span className="text-ink-soft">Aggiorno…</span>
                  ) : null}
                </div>

                <details className="mt-3">
                  <summary className="cursor-pointer text-[13px] underline decoration-rule-strong underline-offset-4 hover:decoration-ink">
                    Attività recente ({application.events.length})
                  </summary>
                  <ul className="mt-3 space-y-2.5 border-l border-rule pl-4">
                    {application.events.map((event) => (
                      <li key={`${event.at}-${event.label}`} className="text-[12px] leading-relaxed">
                        <span className="text-ink-soft">{formatDate(event.at)}</span>{" "}
                        {event.label}{" "}
                        <span className="text-ink-soft">({actorLabels[event.actor]})</span>
                      </li>
                    ))}
                  </ul>
                </details>

                <div className="mt-4 flex flex-wrap gap-4 text-[13px]">
                  <Link
                    to={`/annunci/${application.jobId}`}
                    className="underline decoration-rule-strong underline-offset-4 hover:decoration-ink"
                  >
                    Apri annuncio
                  </Link>
                  <Link
                    to={`/tailoring/${application.jobId}`}
                    className="underline decoration-rule-strong underline-offset-4 hover:decoration-ink"
                  >
                    Rivedi il CV
                  </Link>
                  <Link
                    to={`/lettera/${application.jobId}`}
                    className="underline decoration-rule-strong underline-offset-4 hover:decoration-ink"
                  >
                    Apri la lettera
                  </Link>
                </div>

                {/* La revisione umana non è attiva in beta: il pulsante esiste
                    solo se l'ambiente la abilita, e solo su candidature inviate. */}
                {REVIEW_ENABLED && application.status === "submitted_manually" ? (
                  isReviewRequested(application) ? (
                    <div className="mt-4">
                      <Note tone="info" title="Revisione finale richiesta">
                        In attesa del riscontro di un revisore. Aggiorna lo stato quando arriva.
                      </Note>
                    </div>
                  ) : (
                    <div className="mt-4 flex flex-wrap items-center gap-3">
                      <button
                        type="button"
                        className={buttonClass({ variant: "secondary" })}
                        onClick={() => void askForReview(application)}
                        disabled={reviewPending === application.id}
                      >
                        {reviewPending === application.id
                          ? "Invio la richiesta…"
                          : "Richiedi revisione finale"}
                      </button>
                      <span className="text-[12px] text-ink-soft">
                        Un revisore controlla CV e lettera prima dell'invio.
                      </span>
                    </div>
                  )
                ) : null}
              </article>
            ))}
          </div>
        ) : !error ? (
          <EmptyState
            title="Nessuna candidatura ancora"
            description="Le candidature compaiono qui quando salvi un annuncio e inizi a lavorare sul CV. La cronologia tiene traccia di approvazioni e invii email."
            action={
              <Link to="/ricerca" className={buttonClass()}>
                Cerca annunci
              </Link>
            }
          />
        ) : null}
      </div>
    </>
  );
}
