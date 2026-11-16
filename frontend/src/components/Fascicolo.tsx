import { cn } from "../lib/cn";

export function Fascicolo({
  score,
  reasons,
  variant = "full",
  className,
}: {
  score: number;
  reasons: string[];
  variant?: "full" | "compact";
  className?: string;
}) {
  const Heading = variant === "full" ? "h2" : "h3";
  const compact = variant === "compact";

  return (
    <section
      aria-label="Fascicolo"
      className={cn(
        "border-t border-rule",
        compact ? "mt-4 pt-4" : "mt-10 pt-7",
        className,
      )}
    >
      <div className="flex items-start justify-between gap-4">
        <div>
          <Heading
            className={cn(
              "font-sans font-semibold text-ink",
              compact ? "text-[13px]" : "text-[20px]",
            )}
          >
            Fascicolo
          </Heading>
          <p
            className={cn(
              "mt-1 text-ink-soft",
              compact ? "text-[11px] leading-relaxed" : "text-[12px] leading-relaxed",
            )}
          >
            Affinità calcolata sui dati del profilo.
          </p>
        </div>
        <p
          className={cn(
            "shrink-0 font-medium leading-none tabular-nums text-ink",
            compact ? "text-[24px]" : "text-[40px]",
          )}
        >
          {score}%
        </p>
      </div>

      {reasons.length > 0 ? (
        <ul className={cn("space-y-2", compact ? "mt-3" : "mt-4")}>
          {reasons.map((reason) => (
            <li
              key={reason}
              className={cn(
                "flex gap-2 leading-relaxed text-ink-soft",
                compact ? "text-[12px]" : "text-[13px]",
              )}
            >
              <span className="mt-[7px] size-1 shrink-0 bg-rule-strong" aria-hidden />
              {reason}
            </li>
          ))}
        </ul>
      ) : (
        <p className={cn("text-ink-soft", compact ? "mt-3 text-[12px]" : "mt-4 text-[13px]")}>
          Il punteggio non è ancora disponibile per questo annuncio.
        </p>
      )}
    </section>
  );
}
