import { CircleAlert, CheckCircle2, Info } from "lucide-react";
import type { ReactNode } from "react";
import { cn } from "../lib/cn";

type Tone = "info" | "error" | "success";

const styles: Record<Tone, string> = {
  info: "border-pop/20 bg-pop-soft/70",
  error: "border-alert/40 bg-alert-soft",
  success: "border-verified/30 bg-verified-soft",
};

const icons = {
  info: Info,
  error: CircleAlert,
  success: CheckCircle2,
} as const;

export function Note({
  tone = "info",
  title,
  children,
}: {
  tone?: Tone;
  title: string;
  children?: ReactNode;
}) {
  const Icon = icons[tone];
  return (
    <div
      className={cn("flex gap-3 rounded-xl border p-4", styles[tone])}
      role={tone === "error" ? "alert" : "status"}
      aria-live={tone === "error" ? "assertive" : "polite"}
    >
      <Icon
        size={17}
        className={cn("mt-0.5 shrink-0", tone === "error" ? "text-alert" : tone === "success" ? "text-verified" : "text-pop")}
        aria-hidden
      />
      <div className="min-w-0">
        <p className="text-[14px] font-semibold text-ink">{title}</p>
        {children ? (
          <div className="mt-1 text-[14px] leading-[1.6] text-ink-soft">{children}</div>
        ) : null}
      </div>
    </div>
  );
}
