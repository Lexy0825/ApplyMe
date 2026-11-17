import { useEffect, useState } from "react";
import { applyPalette, PALETTE_EVENT, readPaletteId } from "./palettes";

export function usePalette() {
  const [paletteId, setPaletteId] = useState(readPaletteId);

  useEffect(() => {
    const sync = () => setPaletteId(readPaletteId());
    window.addEventListener(PALETTE_EVENT, sync);
    return () => window.removeEventListener(PALETTE_EVENT, sync);
  }, []);

  return { paletteId, setPalette: applyPalette };
}
