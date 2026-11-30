/**
 * Strumenti annunciati ma non ancora costruiti: compaiono come "in arrivo",
 * senza route e senza consumo di crediti. Il testo è volutamente breve per non
 * promettere tempi o prezzi.
 */
const TOOLS = [
  "Colloquio simulato in testo",
  "Coach stipendio",
  "Analisi del portfolio",
];

export function ComingSoonTools({ className = "" }: { className?: string }) {
  return (
    <div
      className={`rounded-xl border border-dashed border-rule-strong bg-surface px-4 py-3 ${className}`}
      data-testid="coming-soon"
    >
      <p className="text-[12px] font-semibold uppercase tracking-[0.14em] text-ink-soft">
        In arrivo
      </p>
      <p className="mt-1 text-[12.5px] leading-relaxed text-ink-soft">
        {TOOLS.join(" · ")}. Non sono ancora disponibili, non hanno una data e non
        consumano crediti.
      </p>
    </div>
  );
}
