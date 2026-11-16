import type { ReactNode } from "react";

export function EmptyState({
  title,
  description,
  action,
  icon,
}: {
  title: string;
  description: string;
  action?: ReactNode;
  icon?: ReactNode;
}) {
  return (
    <div className="rounded-2xl border border-rule bg-surface px-6 py-12 text-center">
      {icon ? <div className="mx-auto mb-4 flex size-12 items-center justify-center rounded-2xl bg-pop-soft text-pop">{icon}</div> : null}
      <h2 className="text-[22px] font-bold tracking-tight">{title}</h2>
      <p className="mx-auto mt-2 max-w-[52ch] text-sm leading-relaxed text-ink-soft">{description}</p>
      {action ? <div className="mt-5 flex justify-center">{action}</div> : null}
    </div>
  );
}
