import "@fontsource-variable/archivo/wdth.css";
import "leaflet/dist/leaflet.css";
import "./index.css";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { RouterProvider } from "react-router";
import { Toaster } from "sonner";

import { ensureCsrf } from "@/api/client";
import { router } from "@/router";

void ensureCsrf();

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } },
});

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
      <Toaster position="top-center" toastOptions={{ style: { fontFamily: "inherit" } }} />
    </QueryClientProvider>
  </StrictMode>,
);
