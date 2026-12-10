import { copyFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { defineConfig, loadEnv, type Plugin } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// Il backend locale non abilita CORS per la porta del dev server: il proxy
// mantiene le richieste same-origin. In produzione usare VITE_API_BASE_URL.
const backend = "http://127.0.0.1:8000";

/** Origini API da autorizzare in `connect-src` quando il backend è su altro host. */
function apiOrigins(value: string | undefined): string[] {
  if (!value) return [];
  try {
    const url = new URL(value);
    if (url.protocol !== "https:" && url.protocol !== "http:") return [];
    return [url.origin];
  } catch {
    return [];
  }
}

function buildCsp(apiBaseUrl: string | undefined): string {
  return [
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data: blob:",
    "font-src 'self' data:",
    `connect-src ${["'self'", "https://*.supabase.co", ...apiOrigins(apiBaseUrl)].join(" ")}`,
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

function securityHeaders(csp: string, pages = false): Plugin {
  return {
    name: "applyme-security-headers",
    apply: "build",
    transformIndexHtml(html) {
      // `index.html` dichiara già il referrer: non duplicare il meta tag.
      const referrer = html.includes('name="referrer"')
        ? ""
        : '  <meta name="referrer" content="no-referrer" />\n';
      return html.replace(
        "</head>",
        `  <meta http-equiv="Content-Security-Policy" content="${metaCsp(csp)}" />\n${referrer}</head>`,
      );
    },
    generateBundle() {
      if (pages) return;
      const headers = staticHeaders(csp);
      this.emitFile({ type: "asset", fileName: "_headers", source: headersFile(headers) });
      this.emitFile({ type: "asset", fileName: ".htaccess", source: htaccessFile(headers) });
    },
    writeBundle(options) {
      if (!pages) return;
      // GitHub Pages non riscrive le route lato server: le URL del
      // BrowserRouter ricadono su 404.html, che è la stessa app. `.nojekyll`
      // evita che Jekyll scarti `assets`.
      const dir = options.dir ?? "dist";
      copyFileSync(join(dir, "index.html"), join(dir, "404.html"));
      writeFileSync(join(dir, ".nojekyll"), "");
    },
  };
}

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "VITE_");
  return {
    // Build statico per GitHub Pages: base path dedicato, dev resta su "/".
    base: mode === "gh-pages" ? "/ApplyMe/" : "/",
    plugins: [
      react(),
      tailwindcss(),
      securityHeaders(buildCsp(env.VITE_API_BASE_URL), mode === "gh-pages"),
    ],
    build: { sourcemap: false },
    server: {
      host: "127.0.0.1",
      port: 5173,
      proxy: {
        "/api": { target: backend, changeOrigin: true },
        "/v1": { target: backend, changeOrigin: true },
      },
    },
  };
});
