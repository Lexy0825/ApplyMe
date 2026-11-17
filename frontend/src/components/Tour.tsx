import { ChevronLeft, ChevronRight, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { cn } from "../lib/cn";

export interface TourStep {
  id: string;
  title: string;
  body: string;
  target: string;
  route?: string;
}

interface Rect {
  top: number;
  left: number;
  width: number;
  height: number;
}

function readRect(selector: string): Rect | null {
  const element = document.querySelector<HTMLElement>(selector);
  if (!element) return null;
  const rect = element.getBoundingClientRect();
  if (rect.width === 0 && rect.height === 0) return null;
  return { top: rect.top, left: rect.left, width: rect.width, height: rect.height };
}

function clamp(value: number, min: number, max: number): number {
  return Math.min(Math.max(value, min), max);
}

export function Tour({
  steps,
  open,
  onClose,
}: {
  steps: TourStep[];
  open: boolean;
  onClose: () => void;
}) {
  const navigate = useNavigate();
  const location = useLocation();
  const dialogRef = useRef<HTMLDivElement>(null);
  const previousFocus = useRef<HTMLElement | null>(null);
  const closeRef = useRef(onClose);
  closeRef.current = onClose;
  const [index, setIndex] = useState(0);
  const [rect, setRect] = useState<Rect | null>(null);
  const step = steps[index];
  const isLast = index === steps.length - 1;

  useEffect(() => {
    if (!open) return;
    setIndex(0);
    previousFocus.current = document.activeElement as HTMLElement | null;
  }, [open]);

  useEffect(() => {
    if (!open || !step) return;
    if (step.route && location.pathname !== step.route) {
      navigate(step.route);
    }
  }, [open, step, location.pathname, navigate]);

  useEffect(() => {
    if (!open || !step) return;
    let timer = 0;
    const measure = () => {
      const next = readRect(step.target);
      setRect(next);
      if (next) {
        const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        document
          .querySelector<HTMLElement>(step.target)
          ?.scrollIntoView({
            block: "center",
            inline: "nearest",
            behavior: reduced ? "auto" : "smooth",
          });
      }
    };
    timer = window.setTimeout(measure, 180);
    window.addEventListener("resize", measure);
    window.addEventListener("scroll", measure, true);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("resize", measure);
      window.removeEventListener("scroll", measure, true);
    };
  }, [open, step, location.pathname]);

  useEffect(() => {
    if (!open) return;
    const dialog = dialogRef.current;
    dialog?.focus();
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        closeRef.current();
        return;
      }
      if (event.key === "ArrowRight") {
        event.preventDefault();
        setIndex((value) => Math.min(value + 1, steps.length - 1));
        return;
      }
      if (event.key === "ArrowLeft") {
        event.preventDefault();
        setIndex((value) => Math.max(value - 1, 0));
        return;
      }
      if (event.key !== "Tab" || !dialog) return;
      const focusable = Array.from(
        dialog.querySelectorAll<HTMLElement>(
          'button:not([disabled]), [href], input:not([disabled]), [tabindex]:not([tabindex="-1"])',
        ),
      );
      if (focusable.length === 0) {
        event.preventDefault();
        return;
      }
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("keydown", onKeyDown);
      previousFocus.current?.focus?.();
    };
  }, [open, steps.length]);

  const popupStyle = useMemo(() => {
    if (!rect || typeof window === "undefined" || window.innerWidth < 640) return undefined;
    const width = 360;
    const estimatedHeight = 250;
    const left = clamp(rect.left + rect.width / 2 - width / 2, 16, window.innerWidth - width - 16);
    const fitsBelow = rect.top + rect.height + 16 + estimatedHeight < window.innerHeight;
    const top = fitsBelow
      ? rect.top + rect.height + 16
      : Math.max(16, rect.top - estimatedHeight - 16);
    return { top, left, width, right: "auto", bottom: "auto" };
  }, [rect]);

  if (!open || !step) return null;

  return (
    <div className="fixed inset-0 z-[70]" aria-live="polite">
      <div className="absolute inset-0 bg-ink/55" aria-hidden />
      {rect ? (
        <div
          className="pointer-events-none fixed z-[71] rounded-xl ring-4 ring-marker"
          style={{
            top: Math.max(4, rect.top - 6),
            left: Math.max(4, rect.left - 6),
            width: rect.width + 12,
            height: rect.height + 12,
          }}
          aria-hidden
        />
      ) : null}

      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={`tour-title-${step.id}`}
        tabIndex={-1}
        style={popupStyle}
        className={cn(
          "fixed z-[72] rounded-2xl border border-rule-strong bg-surface p-5 shadow-[0_30px_80px_-30px_rgba(0,0,0,0.6)]",
          "inset-x-4 bottom-4 sm:bottom-auto",
        )}
      >
        <div className="flex items-start justify-between gap-4">
          <p className="text-[10px] font-semibold uppercase tracking-[0.2em] text-ink-soft">
            Tutorial · {index + 1}/{steps.length}
          </p>
          <button
            type="button"
            onClick={onClose}
            className="inline-flex size-7 shrink-0 items-center justify-center rounded-md text-ink-soft hover:bg-pop-soft hover:text-ink"
            aria-label="Salta tutorial"
          >
            <X size={15} aria-hidden />
          </button>
        </div>
        <h2 id={`tour-title-${step.id}`} className="mt-2 text-[20px] leading-tight">
          {step.title}
        </h2>
        <p className="mt-2 text-[13px] leading-relaxed text-ink-soft">{step.body}</p>

        <div className="mt-4 flex items-center justify-between gap-3">
          <button
            type="button"
            onClick={() => setIndex((value) => Math.max(value - 1, 0))}
            disabled={index === 0}
            className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-[12px] font-medium text-ink-soft hover:bg-pop-soft disabled:opacity-35"
          >
            <ChevronLeft size={14} aria-hidden /> Indietro
          </button>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-md px-2 py-1 text-[12px] font-medium text-ink-soft hover:bg-pop-soft"
            >
              Salta tutorial
            </button>
            <button
              type="button"
              onClick={() => (isLast ? onClose() : setIndex((value) => value + 1))}
              className="inline-flex items-center gap-1 rounded-md bg-pop px-3 py-1.5 text-[12px] font-semibold text-white hover:bg-pop-hover"
            >
              {isLast ? "Fine" : "Avanti"}
              {isLast ? null : <ChevronRight size={14} aria-hidden />}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
