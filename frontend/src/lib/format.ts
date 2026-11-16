import type { SalaryView } from "../types";

const numberFormat = new Intl.NumberFormat("it-IT", { maximumFractionDigits: 0 });
const dateFormat = new Intl.DateTimeFormat("it-IT", {
  day: "numeric",
  month: "long",
  year: "numeric",
});

export function formatAmount(value: number, currency: string): string {
  const symbol = currency === "EUR" ? "€" : currency;
  return `${numberFormat.format(value)} ${symbol}`;
}

export function formatSalary(salary: SalaryView): string {
  return `${numberFormat.format(salary.min)}–${numberFormat.format(salary.max)} ${salary.currency === "EUR" ? "€" : salary.currency}`;
}

export function salaryPeriodLabel(period: SalaryView["period"]): string {
  return period === "year" ? "all'anno" : "al mese";
}

export function formatDate(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return dateFormat.format(date);
}

export function relativeDate(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  const days = Math.round((Date.now() - date.getTime()) / 86_400_000);
  if (days <= 0) return "oggi";
  if (days === 1) return "ieri";
  if (days < 7) return `${days} giorni fa`;
  return formatDate(iso);
}

export function workModeLabel(mode: "on-site" | "hybrid" | "remote"): string {
  if (mode === "remote") return "Da remoto";
  if (mode === "hybrid") return "Ibrido";
  return "In sede";
}
