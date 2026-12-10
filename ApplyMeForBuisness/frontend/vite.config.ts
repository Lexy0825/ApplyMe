import { defineConfig, loadEnv, type Plugin } from "vite";
import react from "@vitejs/plugin-react";

// Auth resta sul backend consumer (porta 8000); il portale business gira
// come processo separato (porta 8001). In produzione usare le env VITE_*_URL.
const consumerBackend = "http://127.0.0.1:8000";
const businessBackend = "http://127.0.0.1:8001";

/** Origini API da autorizzare in `connect-src` quando i backend sono su altro host. */
function apiOrigins(...values: (string | undefined)[]): string[] {
  const origins = new Set<string>();
  for (const value of values) {
    if (!value) continue;
    try {
      const url = new URL(value);
      if (url.protocol === "https:" || url.protocol === "http:") origins.add(url.origin);
    } catch {
      // Valore non valido: resta fuori dalla CSP.
    }
  }
  return [...origins];
}

function buildCsp(...apiUrls: (string | undefined)[]): string {
  return [
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data: blob:",
    "font-src 'self' data:",
    `connect-src ${[
      "'self'",
      "https://*.supabase.co",
      ...apiOrigins(...apiUrls),
    ].join(" ")}`,
    "frame-ancestors 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "object-src 'none'",
  ].join("; ");
}

/**
 * Header HTTP del sito statico. Il meta tag in `index.html` resta per gli host
 * che non leggono i file di configurazione; quando li leggono, l'header vince
 * e aggiunge `frame-ancestors`, che un meta tag non può imporre.
 */
function staticHeaders(csp: string): [string, string][] {
  return [
    ["Content-Security-Policy", csp],
    ["X-Content-Type-Options", "nosniff"],
    ["X-Frame-Options", "DENY"],
    ["Referrer-Policy", "no-referrer"],
    ["Permissions-Policy", "camera=(), microphone=(), geolocation=()"],
    ["Cross-Origin-Opener-Policy", "same-origin"],
    ["Cross-Origin-Resource-Policy", "same-origin"],
    ["Strict-Transport-Security", "max-age=31536000; includeSubDomains"],
  ];
}

/** Formato `_headers` di Netlify e Cloudflare Pages. */
function headersFile(headers: [string, string][]): string {
  return `/*\n${headers.map(([name, value]) => `  ${name}: ${value}`).join("\n")}\n`;
}

/** Formato Apache per hosting condiviso; richiede `AllowOverride FileInfo`. */
function htaccessFile(headers: [string, string][]): string {
  return [
    "# Generato da vite.config.ts a ogni build: non modificare a mano.",
    "<IfModule mod_headers.c>",
    ...headers.map(([name, value]) => `  Header always set ${name} "${value}"`),
    "</IfModule>",
    "",
  ].join("\n");
}

function metaCsp(csp: string): string {
  // `frame-ancestors` vale solo come header HTTP: dentro un meta il browser lo
  // ignora e scrive un errore in console. Nell'header resta.
  return csp
    .split("; ")
    .filter((directive) => !directive.startsWith("frame-ancestors"))
    .join("; ");
}

function securityHeaders(csp: string): Plugin {
  return {
    name: "applyme-business-security-headers",
    apply: "build",
    transformIndexHtml(html) {
      // Non duplicare il meta referrer se la pagina lo dichiara già.
      const referrer = html.includes('name="referrer"')
        ? ""
        : '  <meta name="referrer" content="no-referrer" />\n';
      return html.replace(
        "</head>",
        `  <meta http-equiv="Content-Security-Policy" content="${metaCsp(csp)}" />\n${referrer}</head>`,
      );
    },
    generateBundle() {
      const headers = staticHeaders(csp);
      this.emitFile({ type: "asset", fileName: "_headers", source: headersFile(headers) });
      this.emitFile({ type: "asset", fileName: ".htaccess", source: htaccessFile(headers) });
    },
  };
}

export default defineConfig(({ mode, command }) => {
  const env = loadEnv(mode, process.cwd(), "VITE_");
  // Sul deploy multi-servizio il portale è servito sotto /portal: la base
  // costruisce asset e basename del router. In sviluppo resta "/";
  // VITE_PORTAL_BASE="/" ripristina la radice anche in build.
  const base = env.VITE_PORTAL_BASE || (command === "build" ? "/portal/" : "/");
  return {
    base,
    plugins: [
      react(),
      securityHeaders(buildCsp(env.VITE_BUSINESS_API_URL, env.VITE_AUTH_API_URL)),
    ],
    build: { sourcemap: false },
    server: {
      host: "127.0.0.1",
      port: 5174,
      proxy: {
        "/business": { target: businessBackend, changeOrigin: true },
        "/v1": { target: consumerBackend, changeOrigin: true },
      },
    },
  };
});
