import { Check, RotateCcw, X } from "lucide-react";
import { cn } from "../lib/cn";
import type { CvChange } from "../types";
import { Badge } from "./Badge";
import { Button } from "./Button";

export type Decision = CvChange["status"];

export function DiffRow({
  change,
  decision,
  locked = false,
  onDecide,
}: {
  change: CvChange;
  decision: Decision;
  locked?: boolean;
  onDecide: (changeId: string, decision: Decision) => void;
}) {
  return (
    <section aria-label={change.section} className="my-3 rounded-2xl border border-rule bg-surface p-5 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 className="font-sans text-[13px] font-semibold text-ink">{change.section}</h3>
        {decision === "accepted" ? (
          <Badge tone="verified">Accettata</Badge>
        ) : decision === "rejected" ? (
          <Badge tone="alert">Rifiutata</Badge>
        ) : (
          <Badge tone="marker">Da rivedere</Badge>
        )}
      </div>

      <div className="mt-4 grid gap-x-8 gap-y-5 sm:grid-cols-2">
        <div>
          <p className="text-[11px] text-ink-soft">Testo attuale</p>
          {change.original ? (
            <p className="mt-2 font-serif text-[16px] leading-relaxed text-ink-soft line-through decoration-alert/50 decoration-1">
              {change.original}
            </p>
          ) : (
            <p className="mt-2 text-[13px] leading-relaxed text-ink-soft">
              Il testo originale non è incluso nella proposta per questo annuncio.
            </p>
          )}
        </div>
        <div>
          <p className="text-[11px] text-ink-soft">Proposta</p>
          <p className="mt-2">
            <span
              className={cn(
                "font-serif text-[16px] leading-relaxed",
                decision === "rejected" ? "text-ink-soft" : "mark px-0.5",
              )}
            >
              {change.adapted}
            </span>
          </p>
          <p className="mt-3 border-l-2 border-marker pl-3 text-[13px] leading-relaxed text-ink-soft">
            {change.reason}
          </p>
        </div>
      </div>

      {locked ? null : (
        <div className="mt-4 flex flex-wrap gap-2">
        <Button
          size="sm"
          variant={decision === "accepted" ? "primary" : "secondary"}
          aria-pressed={decision === "accepted"}
          onClick={() => onDecide(change.id, decision === "accepted" ? "pending" : "accepted")}
        >
          {decision === "accepted" ? <RotateCcw size={14} aria-hidden /> : <Check size={14} aria-hidden />}
          {decision === "accepted" ? "Annulla accettazione" : "Accetta modifica"}
        </Button>
        <Button
          size="sm"
          variant={decision === "rejected" ? "primary" : "ghost"}
          aria-pressed={decision === "rejected"}
          onClick={() => onDecide(change.id, decision === "rejected" ? "pending" : "rejected")}
        >
          <X size={14} aria-hidden />
          {decision === "rejected" ? "Annulla rifiuto" : "Rifiuta"}
        </Button>
        </div>
      )}
    </section>
  );
}
