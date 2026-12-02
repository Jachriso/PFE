import { fileURLToPath, URL } from "node:url";

import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";
import { VitePWA } from "vite-plugin-pwa";

// Dev server: the React app runs on http://localhost:5173 and forwards the API calls
// to Django (http://127.0.0.1:8000), so that the browser sees a single address
// (session cookie and CSRF work as in production).
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  const backend = env.VITE_DEV_BACKEND || "http://127.0.0.1:8000";

  return {
    plugins: [
      react(),
      tailwindcss(),
      VitePWA({
        // The native app (Capacitor, `--mode mobile`) does not need a service worker.
        disable: mode === "mobile",
        registerType: "autoUpdate",
        includeAssets: ["favicon.svg", "apple-touch-icon.png"],
        manifest: {
          name: "Cabas, vos repas de la semaine",
          short_name: "Cabas",
          description: "Commandez vos repas de la semaine, cuisinés par un traiteur, à récupérer près de chez vous.",
          lang: "fr",
          start_url: "/",
          display: "standalone",
          background_color: "#F2F5F3",
          theme_color: "#1E6B47",
          icons: [
            { src: "pwa-192.png", sizes: "192x192", type: "image/png" },
            { src: "pwa-512.png", sizes: "512x512", type: "image/png" },
            { src: "pwa-maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
          ],
        },
        workbox: {
          navigateFallbackDenylist: [/^\/api\//, /^\/_allauth\//, /^\/cms\//, /^\/media\//, /^\/static\//],
        },
      }),
    ],
    resolve: {
      alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) },
    },
    build: {
      rolldownOptions: {
        output: {
          // React and the router change rarely: a separate file stays in the browser cache.
          codeSplitting: {
            groups: [{ name: "react", test: /node_modules[\\/](react|react-dom|react-router|scheduler)[\\/]/ }],
          },
        },
      },
    },
    server: {
      port: 5173,
      proxy: {
        "/api": backend,
        "/_allauth": backend,
        "/media": backend,
      },
    },
  };
});
