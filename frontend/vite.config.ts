import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// Il backend locale non abilita CORS per la porta del dev server: il proxy
// mantiene le richieste same-origin. In produzione usare VITE_API_BASE_URL.
const backend = "http://127.0.0.1:8000";

const CSP = [
  "default-src 'self'",
  "script-src 'self'",
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "font-src 'self' data:",
  "connect-src 'self' https://*.supabase.co",
  "frame-ancestors 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "object-src 'none'",
].join("; ");

function securityMeta(): Plugin {
  return {
    name: "applyme-security-meta",
    apply: "build",
    transformIndexHtml(html) {
      return html.replace(
        "</head>",
        `  <meta http-equiv="Content-Security-Policy" content="${CSP}" />\n` +
          '  <meta name="referrer" content="no-referrer" />\n</head>',
      );
    },
  };
}

export default defineConfig(({ mode }) => ({
  // Build statico per GitHub Pages: base path dedicato, dev resta su "/".
  base: mode === "gh-pages" ? "/ApplyMe/" : "/",
  plugins: [react(), tailwindcss(), securityMeta()],
  build: { sourcemap: false },
  server: {
    host: "127.0.0.1",
    port: 5173,
    proxy: {
      "/api": { target: backend, changeOrigin: true },
      "/v1": { target: backend, changeOrigin: true },
    },
  },
}));
