import { lazy, Suspense, type ReactNode } from "react";
import { createBrowserRouter } from "react-router";

import { AppLayout, PublicLayout } from "@/components/Layout";
import { PageLoader } from "@/components/ui/misc";
import { ForgotPasswordPage, LoginPage, ResetPasswordPage, SignupPage } from "@/pages/Auth";
import { ContentPage, NotFoundPage } from "@/pages/Content";
import Landing from "@/pages/Landing";
import OrdersPage from "@/pages/Orders";
import WeekPage from "@/pages/Week";

// Pages with the map (Leaflet) or only used by providers are loaded on demand.
const OnboardingPage = lazy(() => import("@/pages/ProfilePages").then((m) => ({ default: m.OnboardingPage })));
const ProfilePage = lazy(() => import("@/pages/ProfilePages").then((m) => ({ default: m.ProfilePage })));
const ProviderPage = lazy(() => import("@/pages/Provider"));

const deferred = (element: ReactNode) => <Suspense fallback={<PageLoader />}>{element}</Suspense>;

export const router = createBrowserRouter([
  {
    element: <PublicLayout />,
    children: [
      { path: "/", element: <Landing /> },
      { path: "/connexion", element: <LoginPage /> },
      { path: "/inscription", element: <SignupPage /> },
      { path: "/mot-de-passe/oubli", element: <ForgotPasswordPage /> },
      { path: "/mot-de-passe/nouveau/:key", element: <ResetPasswordPage /> },
      { path: "/pages/:slug", element: <ContentPage /> },
      { path: "*", element: <NotFoundPage /> },
    ],
  },
  {
    element: <AppLayout requireProfile={false} />,
    children: [{ path: "/bienvenue", element: deferred(<OnboardingPage />) }],
  },
  {
    element: <AppLayout />,
    children: [
      { path: "/semaine", element: <WeekPage /> },
      { path: "/commandes", element: <OrdersPage /> },
      { path: "/profil", element: deferred(<ProfilePage />) },
      { path: "/prestataire", element: deferred(<ProviderPage />) },
    ],
  },
]);
