import { workModeLabel } from "../lib/format";
import type { Job } from "../types";

// Tag con gli stessi colori fissi dei badge: restano uguali su ogni palette.
const TAG_CLASSES = [
  "border-stamp/30 bg-stamp-soft text-stamp",
  "border-verified/30 bg-verified-soft text-verified",
  "border-marker bg-marker-soft text-[#27213b]",
  "border-coral/30 bg-coral-soft text-[#a84637]",
  "border-rule-strong bg-paper text-ink-soft",
];

function sourceClass(source: Job["source"]): string {
  if (source === "Remotive" || source === "Adzuna") return TAG_CLASSES[0];
  if (source === "Arbeitnow" || source === "Jooble" || source === "Jobicy") return TAG_CLASSES[1];
  if (source === "Careerjet" || source === "Indeed") return TAG_CLASSES[3];
  if (source === "inPA") return TAG_CLASSES[2];
  return TAG_CLASSES[4];
}

function workModeClass(mode: Job["workMode"]): string {
  if (mode === "remote") return TAG_CLASSES[3];
  return TAG_CLASSES[4];
}

function isFresh(iso: string): boolean {
  const date = new Date(iso);
  return !Number.isNaN(date.getTime()) && Date.now() - date.getTime() <= 7 * 86_400_000;
}

export function JobTags({ job }: { job: Job }) {
  const tags = [
    { label: job.source, className: sourceClass(job.source) },
    { label: workModeLabel(job.workMode), className: workModeClass(job.workMode) },
    ...(isFresh(job.postedAt) ? [{ label: "Nuovo", className: TAG_CLASSES[2] }] : []),
    ...(job.salary ? [{ label: "Stipendio indicato", className: TAG_CLASSES[1] }] : []),
    ...job.tags.map((tag, index) => ({
      label: tag,
      className: TAG_CLASSES[(index + 2) % TAG_CLASSES.length],
    })),
  ];

  return (
    <div className="flex flex-wrap gap-1.5" aria-label="Tag dell'annuncio">
      {tags.map((tag) => (
        <span
          key={`${tag.label}-${tag.className}`}
          className={`inline-flex items-center rounded-full border px-2.5 py-1 text-[11px] font-medium leading-4 ${tag.className}`}
        >
          {tag.label}
        </span>
      ))}
    </div>
  );
}
