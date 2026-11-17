/**
 * Stima indicativa del netto annuale/mensile italiano.
 *
 * Non è una busta paga: applica contributi INPS dipendente, IRPEF a scaglioni
 * e una media di addizionali locali. Serve solo a dare un ordine di grandezza
 * accanto al filtro sulla retribuzione lorda.
 */

const CONTRIBUTI_INPS = 0.0919;
const ADDIZIONALI_LOCALI = 0.015;
const MENSILITA = 13;

function irpefLorda(reddito: number): number {
  const scaglioni = [
    { limite: 28_000, aliquota: 0.23 },
    { limite: 50_000, aliquota: 0.35 },
    { limite: Number.POSITIVE_INFINITY, aliquota: 0.43 },
  ];
  let imposta = 0;
  let precedente = 0;
  for (const { limite, aliquota } of scaglioni) {
    if (reddito <= precedente) break;
    imposta += (Math.min(reddito, limite) - precedente) * aliquota;
    precedente = limite;
  }
  return imposta;
}

/** Detrazione per lavoro dipendente (importi indicativi 2025-2026). */
function detrazioneLavoro(reddito: number): number {
  if (reddito <= 15_000) return 1_955;
  if (reddito <= 28_000) return 1_910 + (1_190 * (28_000 - reddito)) / 13_000;
  if (reddito <= 50_000) return 1_910 + (1_190 * (50_000 - reddito)) / 22_000;
  return 0;
}

export interface NetSalaryEstimate {
  /** Netto annuo stimato */
  annual: number;
  /** Netto mensile stimato su 13 mensilità */
  monthly: number;
  /** Peso di contributi e imposte sul lordo (0-1) */
  taxRate: number;
}

export function estimateNetMonthly(grossAnnual: number): NetSalaryEstimate | null {
  if (!Number.isFinite(grossAnnual) || grossAnnual <= 0) return null;
  const contributi = grossAnnual * CONTRIBUTI_INPS;
  const imponibile = grossAnnual - contributi;
  const irpef = Math.max(0, irpefLorda(imponibile) - detrazioneLavoro(imponibile));
  const addizionali = imponibile * ADDIZIONALI_LOCALI;
  const netAnnual = grossAnnual - contributi - irpef - addizionali;
  return {
    annual: netAnnual,
    monthly: netAnnual / MENSILITA,
    taxRate: 1 - netAnnual / grossAnnual,
  };
}

const euro = new Intl.NumberFormat("it-IT", {
  style: "currency",
  currency: "EUR",
  maximumFractionDigits: 0,
});

export function formatEuro(value: number): string {
  return euro.format(value);
}
