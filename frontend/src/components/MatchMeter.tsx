export function MatchMeter({ score }: { score: number }) {
  if (score <= 0) {
    return <span className="text-[12px] text-ink-soft">Match non calcolato</span>;
  }

  return (
    <div className="flex w-[92px] flex-col items-end gap-1">
      <p className="text-[13px] font-medium tabular-nums">
        {score}% <span className="font-normal text-ink-soft">affinità</span>
      </p>
      <div className="h-[3px] w-full bg-rule" aria-hidden>
        <div className="h-full bg-ink" style={{ width: `${Math.min(score, 100)}%` }} />
      </div>
    </div>
  );
}
