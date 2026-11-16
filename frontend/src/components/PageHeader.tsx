import type { ReactNode } from "react";

export function PageHeader({
  title,
  description,
  actions,
}: {
  title: string;
  description: string;
  actions?: ReactNode;
}) {
  return (
    <header className="mb-8 border-b border-rule pb-7 sm:mb-10">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="max-w-[62ch]">
          <h1 className="text-[30px] font-bold leading-[1.08] tracking-[-0.04em] sm:text-[40px]">{title}</h1>
          <p className="mt-3 max-w-[58ch] text-[15px] leading-relaxed text-ink-soft">{description}</p>
        </div>
        {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
      </div>
    </header>
  );
}
