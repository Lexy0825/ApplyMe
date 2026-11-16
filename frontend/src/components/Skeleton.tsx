export function SkeletonRows({ rows = 3 }: { rows?: number }) {
  return (
    <div role="status" aria-live="polite" className="space-y-5 py-5">
      <span className="sr-only">Caricamento in corso</span>
      {Array.from({ length: rows }).map((_, index) => (
        <div key={index} className="space-y-2 border-b border-rule pb-5">
          <div className="h-3 w-24 animate-pulse bg-rule/70" />
          <div className="h-5 w-2/3 animate-pulse bg-rule/50" />
          <div className="h-3 w-1/2 animate-pulse bg-rule/40" />
        </div>
      ))}
    </div>
  );
}

export function SkeletonBlock({ className }: { className?: string }) {
  return <div className={`animate-pulse bg-rule/40 ${className ?? "h-24 w-full"}`} aria-hidden />;
}
