import { lazy, Suspense, type ReactNode } from "react";
import { createBrowserRouter } from "react-router";

import { AppLayout, PublicLayout, RoleRoute } from "@/components/Layout";
import { PageLoader } from "@/components/ui/misc";
import { ForgotPasswordPage, LoginPage, ResetPasswordPage, SignupPage } from "@/pages/Auth";
import { ContentPage, NotFoundPage } from "@/pages/Content";
import Landing from "@/pages/Landing";
import OrderDetailPage from "@/pages/OrderDetail";
import OrdersPage from "@/pages/Orders";
import WeekPage from "@/pages/Week";

// Pages with the map (Leaflet) or only used by the caterer or the team are loaded on demand.
const OnboardingPage = lazy(() => import("@/pages/ProfilePages").then((m) => ({ default: m.OnboardingPage })));
const ProfilePage = lazy(() => import("@/pages/ProfilePages").then((m) => ({ default: m.ProfilePage })));
const ProviderPage = lazy(() => import("@/pages/Provider"));
const AdminPage = lazy(() => import("@/pages/Admin"));

const deferred = (element: ReactNode) => <Suspense fallback={<PageLoader />}>{element}</Suspense>;

/**
 * Each profile has its own pages (see lib/roles.ts). Opening the page of another profile sends
 * back to one's own home page; the API refuses the data anyway (403).
 */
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
    children: [
      {
        element: <RoleRoute roles={["student"]} />,
        children: [{ path: "/bienvenue", element: deferred(<OnboardingPage />) }],
      },
    ],
  },
  {
    element: <AppLayout />,
    children: [
      {
        // Student: the only profile that orders.
        element: <RoleRoute roles={["student"]} />,
        children: [
          { path: "/semaine", element: <WeekPage /> },
          { path: "/commandes", element: <OrdersPage /> },
          { path: "/commandes/:id", element: <OrderDetailPage /> },
        ],
      },
      {
        // Caterer: the orders received.
        element: <RoleRoute roles={["provider"]} />,
        children: [{ path: "/prestataire", element: deferred(<ProviderPage />) }],
      },
      {
        // Administrator: key figures and the back-office.
        element: <RoleRoute roles={["admin"]} />,
        children: [{ path: "/admin", element: deferred(<AdminPage />) }],
      },
      // Everyone has a profile page, different for each profile.
      { path: "/profil", element: deferred(<ProfilePage />) },
    ],
  },
]);
