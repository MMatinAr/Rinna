import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const backendTarget = "http://127.0.0.1:8000";

// Django mounts every app at its own root (/auth, /cafe, /commerce, /market,
// /roastery, ...), so the dev server forwards each of those prefixes to the
// local API. Browser navigations (Accept: text/html) for routes that share a
// prefix with the API (like /cafe, /roastery, /marketplace or /admin) must
// still reach the SPA, so they bypass the proxy.
const apiPrefixes = [
  "auth",
  "cafe",
  "commerce",
  "customer",
  "market",
  "marketplace",
  "manufacturer",
  "invitations",
  "public",
  "roastery",
  "leads",
  "admin",
  "media"
];

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: Object.fromEntries(
      apiPrefixes.map(prefix => [
        `/${prefix}`,
        {
          target: backendTarget,
          changeOrigin: true,
          bypass(req) {
            const accept = String(req.headers.accept || "");
            if (accept.includes("text/html")) return "/index.html";
          }
        }
      ])
    )
  }
});
