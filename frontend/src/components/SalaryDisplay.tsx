import { formatSalary, salaryPeriodLabel } from "../lib/format";
import type { SalaryView } from "../types";

export function SalaryDisplay({ salary }: { salary: SalaryView | null }) {
  if (!salary) {
    return <span className="text-[13px] text-ink-soft">Stipendio non indicato nell'annuncio</span>;
  }

  return (
    <span className="inline-flex flex-wrap items-center gap-x-2 gap-y-1">
      <span className="text-[15px] font-medium tabular-nums">{formatSalary(salary)}</span>
      <span className="text-[12px] text-ink-soft">{salaryPeriodLabel(salary.period)}</span>
    </span>
  );
}
