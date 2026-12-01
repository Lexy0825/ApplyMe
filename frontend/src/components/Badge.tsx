import type { ReactNode } from "react";
import { cn } from "../lib/cn";
import type { ApplicationStatus, CvVersionStatus } from "../types";

type Tone = "neutral" | "marker" | "verified" | "alert" | "ink";

// I colori dei badge sono fissi: non seguono la palette del sito.
const tones: Record<Tone, string> = {
  neutral: "border-rule bg-surface text-ink-soft",
  marker: "border-marker bg-marker-soft text-[#27213b]",
  verified: "border-verified/30 bg-verified-soft text-verified",
  alert: "border-alert/30 bg-alert-soft text-alert",
  ink: "border-stamp bg-stamp text-white",
};

export function Badge({
  children,
  tone = "neutral",
  className,
  title,
}: {
  children: ReactNode;
  tone?: Tone;
  className?: string;
  title?: string;
}) {
  return (
    <span
      title={title}
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium leading-4 whitespace-nowrap",
        tones[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}

export const applicationLabels: Record<ApplicationStatus, string> = {
  draft: "Bozza",
  ready: "Pronta",
  submitted_manually: "Inviata",
  interviewing: "Colloquio",
  rejected: "Rifiutata",
  offer: "Offerta",
  withdrawn: "Ritirata",
  archived: "Archiviata",
};

const applicationTones: Record<ApplicationStatus, Tone> = {
  draft: "neutral",
  ready: "marker",
  submitted_manually: "verified",
  interviewing: "ink",
  rejected: "alert",
  offer: "verified",
  withdrawn: "neutral",
  archived: "neutral",
};

export function ApplicationStatusBadge({ status }: { status: ApplicationStatus }) {
  return <Badge tone={applicationTones[status]}>{applicationLabels[status]}</Badge>;
}

const cvLabels: Record<CvVersionStatus, string> = {
  draft: "Bozza",
  pending_review: "Da rivedere",
  approved: "Approvato",
  superseded: "Sostituito",
  rejected: "Rifiutato",
};

export function CvStatusBadge({ status }: { status: CvVersionStatus }) {
  const tone: Tone =
    status === "approved"
      ? "verified"
      : status === "pending_review"
        ? "marker"
        : status === "rejected"
          ? "alert"
          : "neutral";
  return <Badge tone={tone}>{cvLabels[status]}</Badge>;
}
