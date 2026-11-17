import { ChevronDown, Palette as PaletteIcon } from "lucide-react";
import { useState } from "react";
import { cn } from "../lib/cn";
import { PALETTES, type Palette } from "../lib/palettes";
import { usePalette } from "../lib/usePalette";

function Swatches({
  palette,
  active,
  tone,
}: {
  palette: Palette;
  active: boolean;
  tone: "dark" | "light";
}) {
  return (
    <span
      aria-hidden
      className={cn(
        "flex h-5 w-8 shrink-0 overflow-hidden rounded-[3px]",
        active
          ? tone === "dark"
            ? "ring-2 ring-paper"
            : "ring-2 ring-ink"
          : tone === "dark"
            ? "ring-1 ring-paper/25"
            : "ring-1 ring-ink/20",
      )}
    >
      <span className="flex-1" style={{ backgroundColor: palette.canvas }} />
      <span className="flex-1" style={{ backgroundColor: palette.ink }} />
      <span className="flex-1" style={{ backgroundColor: palette.accent }} />
    </span>
  );
}

/** Menu temporaneo: dodici palette da tre colori. Non è un'impostazione salvata. */
export function PalettePicker({
  tone = "dark",
  className,
}: {
  tone?: "dark" | "light";
  className?: string;
}) {
  const { paletteId, setPalette } = usePalette();
  const dark = tone === "dark";

  return (
    <section aria-label="Palette colori" className={className}>
      <div className="flex items-baseline justify-between gap-2">
        <p
          className={cn(
            "text-[10px] font-semibold uppercase tracking-[0.18em]",
            dark ? "text-paper/45" : "text-ink-soft",
          )}
        >
          Palette
        </p>
        <span className={cn("text-[10px]", dark ? "text-paper/35" : "text-ink-soft/70")}>
          temporaneo
        </span>
      </div>

      <div className="mt-2 grid grid-cols-2 gap-x-1 gap-y-0.5">
        {PALETTES.map((palette) => {
          const active = palette.id === paletteId;
          return (
            <button
              key={palette.id}
              type="button"
              onClick={() => setPalette(palette.id)}
              aria-pressed={active}
              title={`${palette.name} · ${palette.canvas} ${palette.ink} ${palette.accent}`}
              className={cn(
                "flex items-center gap-2 rounded-md px-1.5 py-1 text-left transition-colors",
                dark ? "hover:bg-paper/10" : "hover:bg-pop-soft",
                active && (dark ? "bg-paper/15" : "bg-pop-soft"),
              )}
            >
              <Swatches palette={palette} active={active} tone={tone} />
              <span
                className={cn(
                  "truncate text-[11px] font-medium",
                  dark
                    ? active
                      ? "text-paper"
                      : "text-paper/70"
                    : active
                      ? "text-ink"
                      : "text-ink-soft",
                )}
              >
                {palette.name}
              </span>
            </button>
          );
        })}
      </div>
    </section>
  );
}

/** Versione compatta per la landing: si apre dall'angolo in alto a destra. */
export function PaletteMenu() {
  const [open, setOpen] = useState(false);

  return (
    <div className="fixed right-4 top-4 z-40">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        aria-expanded={open}
        data-tour="landing-palette"
        className="inline-flex h-9 items-center gap-2 rounded-full border border-rule-strong bg-surface px-3 text-[12px] font-semibold text-ink shadow-[0_10px_30px_-18px_rgba(0,0,0,0.45)] hover:border-ink"
      >
        <PaletteIcon size={14} aria-hidden />
        Palette
        <ChevronDown
          size={13}
          aria-hidden
          className={cn("transition-transform", open && "rotate-180")}
        />
      </button>

      {open ? (
        <div className="absolute right-0 mt-2 w-[268px] rounded-xl border border-rule bg-surface p-3 shadow-[0_24px_60px_-30px_rgba(0,0,0,0.5)]">
          <PalettePicker tone="light" />
        </div>
      ) : null}
    </div>
  );
}
