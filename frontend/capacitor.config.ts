import type { CapacitorConfig } from "@capacitor/cli";

// Mobile app (Android / iOS): Capacitor wraps the same React build (folder dist/).
// Build with `npm run cap:sync`. The app calls Django on http://10.0.2.2:8000 (Android emulator),
// or on the VITE_API_URL written in frontend/.env.mobile (see src/api/client.ts).
const config: CapacitorConfig = {
  appId: "fr.cabas.app",
  appName: "Cabas",
  webDir: "dist",
  // Development only: lets the app call a Django server in plain http (http://10.0.2.2:8000).
  // Android also needs android:usesCleartextTraffic="true" in android/app/src/main/AndroidManifest.xml
  // (see the README). In production the API is served over https and none of this is needed.
  android: { allowMixedContent: true },
};

export default config;
