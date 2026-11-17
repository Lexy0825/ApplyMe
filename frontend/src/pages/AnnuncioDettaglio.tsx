import { ArrowLeft, Bookmark, BookmarkCheck, ExternalLink } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { Button, buttonClass } from "../components/Button";
import { EmptyState } from "../components/EmptyState";
import { Fascicolo } from "../components/Fascicolo";
import { JobDescription } from "../components/JobDescription";
import { JobTags } from "../components/JobTags";
import { Note } from "../components/Note";
import { PageHeader } from "../components/PageHeader";
import { SalaryDisplay } from "../components/SalaryDisplay";
import { SkeletonBlock } from "../components/Skeleton";
import { api } from "../lib/api";
import { useAppState } from "../lib/appState";
import { formatDate, workModeLabel } from "../lib/format";
import { safeExternalUrl } from "../lib/safety";
import useAsync from "../lib/useAsync";

export default function AnnuncioDettaglio() {
  const { jobId = "" } = useParams();
  const { data: result, loading, error } = useAsync(`job:${jobId}`, () => api.getJob(jobId));
  const job = result?.data ?? null;
  const sourceUrl = safeExternalUrl(job?.sourceUrl);
  const { savedJobIds, toggleSaved, approvedCvJobId } = useAppState();
  const saved = savedJobIds.includes(jobId);

  if (loading) {
    return (
      <>
        <SkeletonBlock className="h-8 w-2/3" />
        <div className="mt-6 grid gap-10 lg:grid-cols-[minmax(0,1fr)_320px]">
          <SkeletonBlock className="h-96 w-full" />
          <SkeletonBlock className="h-72 w-full" />
        </div>
      </>
    );
  }

  if (error) {
    return (
      <>
        <PageHeader title="Annuncio" description="Dettaglio dell'annuncio selezionato." />
        <Note tone="error" title="Impossibile aprire l'annuncio">
          {error}
        </Note>
      </>
    );
  }

  if (!job) {
    return (
      <EmptyState
        title="Annuncio non disponibile"
        description="Il link non corrisponde a un annuncio salvato. Torna alla ricerca e scegli un risultato."
        action={
          <Link to="/ricerca" className={buttonClass()}>
            Torna alla ricerca
          </Link>
        }
      />
    );
  }

  return (
    <>
      <Link
        to="/ricerca"
        className="mb-6 inline-flex items-center gap-1.5 text-[13px] text-ink-soft hover:text-ink"
      >
        <ArrowLeft size={14} aria-hidden />
        Ricerca annunci
      </Link>

      <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_320px]">
        <article>
          <div className="flex flex-wrap items-center gap-2 text-[12px] text-ink-soft">
            <JobTags job={job} />
            <span>Pubblicato {formatDate(job.postedAt)}</span>
            {job.savedAt ? <span>Salvato {formatDate(job.savedAt)}</span> : null}
          </div>

          <h1 className="mt-3 text-[30px] leading-[1.1] sm:text-[34px]">{job.title}</h1>
          <p className="mt-2 text-[15px] text-ink-soft">
            {job.company}, {job.location}, {workModeLabel(job.workMode)}
          </p>

          <div className="mt-6 border-y border-rule py-4">
            <SalaryDisplay salary={job.salary} />
            {job.salary ? (
              <p className="mt-2 max-w-[60ch] text-[12px] leading-relaxed text-ink-soft">
                Intervallo dichiarato nella fonte.
              </p>
            ) : null}
          </div>

          <section className="mt-8">
            <h2 className="text-[20px]">L'annuncio</h2>
            <JobDescription description={job.description} />
          </section>

          {job.requirements.length > 0 ? (
            <section className="mt-8 border-t border-rule pt-6">
              <h2 className="text-[20px]">Requisiti</h2>
              <ul className="mt-3 space-y-2.5">
                {job.requirements.map((requirement) => (
                  <li key={requirement} className="flex gap-3 text-[15px] leading-relaxed">
                    <span className="mt-[9px] size-1.5 shrink-0 bg-marker" aria-hidden />
                    {requirement}
                  </li>
                ))}
              </ul>
            </section>
          ) : null}

          <section className="mt-8 border-t border-rule pt-6">
            <h2 className="text-[20px]">Fonte</h2>
            {sourceUrl ? (
              <a
                href={sourceUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-2 inline-flex items-center gap-2 text-[13px] underline decoration-rule-strong underline-offset-4 hover:decoration-ink"
              >
                Apri l'annuncio su {job.source}
                <ExternalLink size={14} aria-hidden />
              </a>
            ) : (
              <p className="mt-2 text-[13px] text-ink-soft">
                La fonte non ha fornito un link valido per questo annuncio.
              </p>
            )}
          </section>

          <Fascicolo score={job.matchScore} reasons={job.matchReasons} />
        </article>

        <aside className="space-y-6 lg:border-l lg:border-rule lg:pl-8">
          <div className="space-y-2 border-t border-rule pt-5 lg:border-t-0 lg:pt-0">
            <Link to={`/tailoring/${job.id}`} className={buttonClass({ className: "w-full" })}>
              Adatta il CV
            </Link>

            {approvedCvJobId === job.id ? (
              <Link
                to={`/lettera/${job.id}`}
                className={buttonClass({ variant: "secondary", className: "w-full" })}
              >
                Apri la lettera
              </Link>
            ) : (
              <div className="border border-rule bg-surface p-3">
                <p className="text-[12px] leading-relaxed text-ink-soft">
                  La lettera si sblocca dopo l'approvazione del CV adattato.
                </p>
                <Link
                  to={`/tailoring/${job.id}`}
                  className="mt-1 inline-block text-[12px] underline underline-offset-4"
                >
                  Vai alla revisione
                </Link>
              </div>
            )}

            <Button
              variant="secondary"
              className="w-full"
              onClick={() => toggleSaved(job.id)}
              aria-pressed={saved}
            >
              {saved ? <BookmarkCheck size={15} aria-hidden /> : <Bookmark size={15} aria-hidden />}
              {saved ? "Rimuovi dai salvati" : "Salva annuncio"}
            </Button>
          </div>

          <div className="border-t border-rule pt-5">
            <p className="text-[12px] leading-relaxed text-ink-soft">
              Puoi adattare il CV, preparare la lettera e inviare la candidatura via email dalla
              pagina Lettera.
            </p>
          </div>
        </aside>
      </div>
    </>
  );
}
