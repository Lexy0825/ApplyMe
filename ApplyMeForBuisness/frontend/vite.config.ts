import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";

// Auth resta sul backend consumer (porta 8000); il portale business gira
// come processo separato (porta 8001). In produzione usare le env VITE_*_URL.
const consumerBackend = "http://127.0.0.1:8000";
const businessBackend = "http://127.0.0.1:8001";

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
    name: "applyme-business-security-meta",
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

export default defineConfig({
  plugins: [react(), securityMeta()],
  build: { sourcemap: false },
  server: {
    host: "127.0.0.1",
    port: 5174,
    proxy: {
      "/business": { target: businessBackend, changeOrigin: true },
      "/v1": { target: consumerBackend, changeOrigin: true },
    },
  },
});
