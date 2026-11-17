import type { InputHTMLAttributes, ReactNode } from "react";
import { cn } from "../lib/cn";

export const inputClass =
  "h-10 w-full rounded-lg border border-rule-strong bg-surface px-3 text-sm text-ink placeholder:text-ink-soft/60 focus:border-pop focus:ring-2 focus:ring-pop/15";

export function Field({
  label,
  htmlFor,
  hint,
  footer,
  children,
}: {
  label: string;
  htmlFor: string;
  hint?: string;
  footer?: ReactNode;
  children: ReactNode;
}) {
  return (
    <div className="space-y-1.5">
      <label htmlFor={htmlFor} className="block text-[14px] font-medium text-ink">
        {label}
      </label>
      {children}
      {hint ? <p className="text-[13px] leading-relaxed text-ink-soft">{hint}</p> : null}
      {footer}
    </div>
  );
}

export function TextInput({ className, ...rest }: InputHTMLAttributes<HTMLInputElement>) {
  return <input className={cn(inputClass, className)} {...rest} />;
}
