import { Link } from "react-router-dom";
import { ApplicationStatusBadge } from "../components/Badge";
import { buttonClass } from "../components/Button";
import { EmptyState } from "../components/EmptyState";
import { Note } from "../components/Note";
import { PageHeader } from "../components/PageHeader";
import { SkeletonRows } from "../components/Skeleton";
import { api } from "../lib/api";
import { formatDate } from "../lib/format";
import useAsync from "../lib/useAsync";

const actorLabels = {
  user: "Tu",
  agent: "Agente",
  system: "Sistema",
} as const;

export default function Applicazioni() {
  const { data, loading, error } = useAsync("applications", () => api.listApplications());

  const total = data?.length ?? 0;
  const sent = data?.filter((application) => application.status === "submitted_manually").length ?? 0;
  const inProgress =
    data?.filter((application) => application.status === "draft" || application.status === "ready")
      .length ?? 0;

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

        {loading ? (
          <SkeletonRows rows={4} />
        ) : data && data.length > 0 ? (
          <div>
            {data.map((application) => (
              <article key={application.id} className="my-3 rounded-2xl border border-rule bg-surface p-5 sm:p-6">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div>
                    <h2 className="text-[20px] leading-snug">{application.role}</h2>
                    <p className="mt-1 text-sm text-ink-soft">{application.company}</p>
                  </div>
                  <div className="flex flex-col items-end gap-1">
                    <ApplicationStatusBadge status={application.status} />
                    <span className="text-[11px] text-ink-soft">
                      Aggiornata {formatDate(application.updatedAt)}
                    </span>
                  </div>
                </div>

                <p className="mt-3 max-w-[68ch] text-[13px] leading-relaxed text-ink-soft">
                  {application.nextAction}
                </p>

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
