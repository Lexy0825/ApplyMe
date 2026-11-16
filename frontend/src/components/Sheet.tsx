import { X } from "lucide-react";
import { useEffect, type ReactNode } from "react";

export function Sheet({
  open,
  onClose,
  title,
  children,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  children: ReactNode;
}) {
  useEffect(() => {
    if (!open) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 lg:hidden">
      <button
        type="button"
        aria-label="Chiudi il menu"
        onClick={onClose}
        className="absolute inset-0 bg-ink/55"
      />
      <div
        role="dialog"
        aria-modal="true"
        aria-label={title}
        className="on-dark absolute inset-y-0 left-0 w-[86%] max-w-[320px] overflow-y-auto bg-ink p-5 text-paper"
      >
        <div className="mb-6 flex items-center justify-between">
          <span className="font-sans text-[24px] font-bold tracking-tight">ApplyMe<span className="text-marker">.</span></span>
          <button
            type="button"
            onClick={onClose}
            className="inline-flex size-10 items-center justify-center rounded-lg border border-paper/25 text-paper"
          >
            <X size={16} aria-hidden />
            <span className="sr-only">Chiudi il menu</span>
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}
