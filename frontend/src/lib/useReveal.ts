import { useEffect } from "react";

/**
 * Rende visibili gli elementi `[data-reveal]` quando entrano nel viewport.
 *
 * Lo stato vive nell'attributo `data-revealed`, così l'animazione è CSS e
 * `prefers-reduced-motion` la spegne già a livello globale. Senza
 * IntersectionObserver (o con un errore) tutto viene mostrato subito: nessun
 * contenuto deve restare nascosto per colpa dell'animazione.
 */
export function useReveal() {
  useEffect(() => {
    const nodes = Array.from(document.querySelectorAll<HTMLElement>("[data-reveal]"));
    if (nodes.length === 0) return;

    const reveal = (node: Element) => node.setAttribute("data-revealed", "true");

    if (typeof IntersectionObserver === "undefined") {
      nodes.forEach(reveal);
      return;
    }

    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (!entry.isIntersecting) continue;
          reveal(entry.target);
          observer.unobserve(entry.target);
        }
      },
      { rootMargin: "0px 0px -8% 0px", threshold: 0.12 },
    );

    nodes.forEach((node) => observer.observe(node));
    return () => observer.disconnect();
  }, []);
}
