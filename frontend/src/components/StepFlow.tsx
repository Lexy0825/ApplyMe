import { Check } from "lucide-react";
import { cn } from "../lib/cn";

export type StepState = "done" | "current" | "todo";

export interface Step {
  label: string;
  detail?: string;
  state: StepState;
}

export function StepFlow({ steps }: { steps: Step[] }) {
  return (
    <ol className="flex flex-wrap gap-x-8 gap-y-4 border-y border-rule py-5">
      {steps.map((step, index) => (
        <li key={step.label} className="flex items-center gap-3">
          <span
            className={cn(
              "flex size-8 shrink-0 items-center justify-center rounded-full border text-[12px] font-semibold tabular-nums",
              step.state === "current" && "border-pop bg-pop text-white",
              step.state === "done" && "border-verified bg-verified text-white",
              step.state === "todo" && "border-rule-strong bg-surface text-ink-soft",
            )}
            aria-hidden
          >
            {step.state === "done" ? <Check size={14} /> : index + 1}
          </span>
          <div>
            <p
              className={cn(
                "text-[13px] font-medium",
                step.state === "todo" ? "text-ink-soft" : "text-ink",
              )}
            >
              {step.label}
            </p>
            {step.detail ? <p className="text-[12px] text-ink-soft">{step.detail}</p> : null}
          </div>
        </li>
      ))}
    </ol>
  );
}
