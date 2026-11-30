import { Bookmark, BookmarkCheck, ExternalLink } from "lucide-react";
import { Link } from "react-router-dom";
import { relativeDate, workModeLabel } from "../lib/format";
import { safeExternalUrl } from "../lib/safety";
import type { Job } from "../types";
import { Fascicolo } from "./Fascicolo";
import { JobTags } from "./JobTags";
import { SalaryDisplay } from "./SalaryDisplay";

export function JobRow({
  job,
  saved,
  onToggleSaved,
}: {
  job: Job;
  saved: boolean;
  onToggleSaved: (jobId: string) => void;
}) {
  return (
    <article className="my-3 rounded-2xl border border-rule bg-surface p-5 transition-colors hover:border-pop/40 sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-4">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-3 text-[12px] text-ink-soft">
            <span>{relativeDate(job.postedAt)}</span>
            {job.savedAt ? <span>Salvato {relativeDate(job.savedAt)}</span> : null}
          </div>

          <h3 className="mt-2.5 text-[20px] leading-snug">
            <Link
              to={`/annunci/${job.id}`}
              className="underline-offset-4 hover:underline focus-visible:underline"
            >
              {job.title}
            </Link>
          </h3>
          <p className="mt-1 text-sm text-ink-soft">
            {job.company}, {job.location}, {workModeLabel(job.workMode)}
          </p>

          <div className="mt-3">
            <JobTags job={job} />
          </div>

          <div className="mt-3">
            <SalaryDisplay salary={job.salary} />
          </div>

          {/* Attribuzione della fonte, con il link all'annuncio originale. */}
          <p className="mt-3 text-[12px] text-ink-soft">
            {safeExternalUrl(job.sourceUrl) ? (
              <a
                href={safeExternalUrl(job.sourceUrl) ?? undefined}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 underline decoration-rule-strong underline-offset-4 hover:decoration-ink"
              >
                Fonte: {job.source}
                <ExternalLink size={12} aria-hidden />
              </a>
            ) : (
              <>Fonte: {job.source}</>
            )}
          </p>
        </div>

        <button
          type="button"
          onClick={() => onToggleSaved(job.id)}
          aria-pressed={saved}
          title={saved ? "Rimuovi dai salvati" : "Salva annuncio"}
          className="inline-flex size-10 items-center justify-center rounded-xl border border-rule-strong bg-surface hover:border-pop hover:bg-pop-soft"
        >
          {saved ? (
            <BookmarkCheck size={16} className="text-verified" aria-hidden />
          ) : (
            <Bookmark size={16} aria-hidden />
          )}
          <span className="sr-only">{saved ? "Rimuovi dai salvati" : "Salva annuncio"}</span>
        </button>
      </div>

      <Fascicolo score={job.matchScore} reasons={job.matchReasons} variant="compact" />
    </article>
  );
}
