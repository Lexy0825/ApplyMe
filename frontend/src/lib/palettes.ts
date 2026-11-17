export interface Palette {
  id: string;
  name: string;
  /** Sfondo del sito */
  canvas: string;
  /** Testo, rail e superfici scure */
  ink: string;
  /** Azioni principali, link e piastra del titolo */
  accent: string;
}

/**
 * Palette temporanee: ognuna ha tre colori (canvas, ink, accent).
 * I valori CSS corrispondenti stanno in src/styles/index.css con
 * html[data-palette="<id>"]. I colori dei badge non dipendono da qui.
 */
export const PALETTES: Palette[] = [
  { id: "carta", name: "Carta", canvas: "#F6F1E7", ink: "#211C15", accent: "#2F5A4B" },
  { id: "gesso", name: "Gesso", canvas: "#F2F2EF", ink: "#1B1C1A", accent: "#3A4358" },
  { id: "nebbia", name: "Nebbia", canvas: "#EEF1F4", ink: "#161B21", accent: "#2C5B86" },
  { id: "salvia", name: "Salvia", canvas: "#EDF1E7", ink: "#1B211A", accent: "#46652E" },
  { id: "caffe", name: "Caffè", canvas: "#F4EDE3", ink: "#221A13", accent: "#8A4526" },
  { id: "prugna", name: "Prugna", canvas: "#F4EEF6", ink: "#201626", accent: "#6A3572" },
  { id: "senape", name: "Senape", canvas: "#F7F1DF", ink: "#211B10", accent: "#7C5A0F" },
  { id: "bordeaux", name: "Bordeaux", canvas: "#F6EDEC", ink: "#1F1516", accent: "#7C2B39" },
  { id: "menta", name: "Menta", canvas: "#EBF2EE", ink: "#14211D", accent: "#1E6157" },
  { id: "lavanda", name: "Lavanda", canvas: "#F1EFF7", ink: "#1A1826", accent: "#4A3E86" },
  { id: "oceano", name: "Oceano", canvas: "#EEF3F4", ink: "#101C22", accent: "#0F5A6D" },
  { id: "indaco", name: "Indaco", canvas: "#F0F1F7", ink: "#17182A", accent: "#343D8F" },
];

export const DEFAULT_PALETTE_ID = "gesso";
export const PALETTE_STORAGE_KEY = "applyme:palette";
export const PALETTE_EVENT = "applyme:palette";

export function isPaletteId(value: string | null | undefined): boolean {
  return Boolean(value) && PALETTES.some((palette) => palette.id === value);
}

export function readPaletteId(): string {
  try {
    const stored = localStorage.getItem(PALETTE_STORAGE_KEY);
    return isPaletteId(stored) ? (stored as string) : DEFAULT_PALETTE_ID;
  } catch {
    return DEFAULT_PALETTE_ID;
  }
}

/** Applica la palette all'elemento html e la ricorda per le visite successive. */
export function applyPalette(id: string): void {
  const next = isPaletteId(id) ? id : DEFAULT_PALETTE_ID;
  document.documentElement.dataset.palette = next;
  try {
    localStorage.setItem(PALETTE_STORAGE_KEY, next);
  } catch {
    /* Storage bloccato: la palette vale solo per questa pagina. */
  }
  window.dispatchEvent(new Event(PALETTE_EVENT));
}

/** Chiamata prima del render per evitare un lampo con la palette sbagliata. */
export function initPalette(): void {
  document.documentElement.dataset.palette = readPaletteId();
}
