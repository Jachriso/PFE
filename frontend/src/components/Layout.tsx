import { ChefHat, LayoutDashboard, LogOut, ReceiptText, ShoppingBag, UserRound, type LucideIcon } from "lucide-react";
import { Link, Navigate, NavLink, Outlet, useLocation } from "react-router";

import { usePages, useMe } from "@/api/queries";
import { Logo } from "@/components/Logo";
import { Button } from "@/components/ui/button";
import { PageLoader } from "@/components/ui/misc";
import { useLogout } from "@/hooks/useLogout";
import { homeOf, type Role } from "@/lib/roles";
import { cn } from "@/lib/utils";

type NavItem = { to: string; label: string; Icon: LucideIcon };

const PROFILE: NavItem = { to: "/profil", label: "Profil", Icon: UserRound };

/** The tabs of each profile. Only the student sees "Ma semaine" and "Mes commandes". */
const NAV: Record<Role, NavItem[]> = {
  student: [
    { to: "/semaine", label: "Ma semaine", Icon: ShoppingBag },
    { to: "/commandes", label: "Mes commandes", Icon: ReceiptText },
    PROFILE,
  ],
  provider: [{ to: "/prestataire", label: "Commandes reçues", Icon: ChefHat }, PROFILE],
  admin: [{ to: "/admin", label: "Administration", Icon: LayoutDashboard }, PROFILE],
};

function Footer({ bottomNav = false }: { bottomNav?: boolean }) {
  const pages = usePages();
  const links = (pages.data ?? []).filter((page) => page.show_in_footer);
  return (
    <footer className={cn("mt-16 border-t border-ligne", bottomNav && "pb-24 md:pb-0")}>
      <div className="mx-auto flex max-w-5xl flex-col gap-4 px-5 py-8 text-sm text-encre-douce sm:flex-row sm:items-center sm:justify-between">
        <nav aria-label="Informations">
          <ul className="flex flex-wrap gap-x-5 gap-y-2">
            {links.map((page) => (
              <li key={page.slug}>
                <Link to={`/pages/${page.slug}`} className="hover:text-encre hover:underline">
                  {page.title}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
        <p>Projet de fin d'études, ECE Paris 2026-2027</p>
      </div>
    </footer>
  );
}

/** Pages of one or several profiles: anyone else goes back to their own home page. */
export function RoleRoute({ roles }: { roles: Role[] }) {
  const me = useMe();
  if (!me.data) return <PageLoader />; // AppLayout, the parent route, handles the visitor who is not logged in
  if (!roles.includes(me.data.role)) return <Navigate to={homeOf(me.data.role)} replace />;
  return <Outlet />;
}

/** Pages reserved to logged-in users. Sends students without a profile to the onboarding. */
export function AppLayout({ requireProfile = true }: { requireProfile?: boolean }) {
  const me = useMe();
  const location = useLocation();
  const doLogout = useLogout();

  if (me.isPending) return <PageLoader />;
  if (!me.data) return <Navigate to="/connexion" replace state={{ from: location.pathname }} />;
  if (requireProfile && me.data.role === "student" && !me.data.profile_completed) {
    return <Navigate to="/bienvenue" replace />;
  }

  const items = NAV[me.data.role];
  const home = homeOf(me.data.role);
  return (
    <div className="flex min-h-dvh flex-col">
      <header className="sticky top-0 z-30 border-b border-ligne bg-fond/95 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-5xl items-center justify-between gap-4 px-5">
          <Link to={home} aria-label="Cabas, accueil">
            <Logo />
          </Link>
          <nav aria-label="Navigation principale" className="hidden md:block">
            <ul className="flex items-center gap-1">
              {items.map(({ to, label }) => (
                <li key={to}>
                  <NavLink
                    to={to}
                    className={({ isActive }) =>
                      cn(
                        "inline-flex h-11 items-center rounded-full px-4 text-[0.9375rem] font-semibold hover:bg-bleu-clair",
                        isActive && "bg-bleu hover:bg-bleu",
                      )
                    }
                  >
                    {label}
                  </NavLink>
                </li>
              ))}
            </ul>
          </nav>
          <Button variant="ghost" size="sm" onClick={doLogout}>
            <LogOut aria-hidden />
            <span className="hidden sm:inline">Se déconnecter</span>
            <span className="sr-only sm:hidden">Se déconnecter</span>
          </Button>
        </div>
      </header>

      <main id="contenu" className="flex-1">
        <Outlet />
      </main>
      <Footer bottomNav />

      <nav
        aria-label="Navigation principale"
        className="fixed inset-x-0 bottom-0 z-30 border-t border-ligne bg-papier pb-[env(safe-area-inset-bottom)] md:hidden"
      >
        <ul className="grid" style={{ gridTemplateColumns: `repeat(${items.length}, minmax(0, 1fr))` }}>
          {items.map(({ to, label, Icon }) => (
            <li key={to}>
              <NavLink
                to={to}
                className={({ isActive }) =>
                  cn(
                    "flex min-h-14 flex-col items-center justify-center gap-0.5 py-2 text-xs font-semibold text-encre-douce",
                    isActive && "text-encre",
                  )
                }
              >
                {({ isActive }) => (
                  <>
                    <span className={cn("rounded-full px-5 py-1", isActive && "bg-bleu")}>
                      <Icon className="size-5" aria-hidden />
                    </span>
                    {label}
                  </>
                )}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
    </div>
  );
}

/** Public pages: landing, login, sign-up, editorial pages. */
export function PublicLayout() {
  const me = useMe();
  return (
    <div className="flex min-h-dvh flex-col">
      <header className="mx-auto flex h-16 w-full max-w-5xl items-center justify-between gap-4 px-5">
        <Link to="/" aria-label="Cabas, accueil">
          <Logo />
        </Link>
        <nav aria-label="Compte" className="flex items-center gap-2">
          {me.data ? (
            <Button asChild size="sm">
              <Link to={homeOf(me.data.role)}>Mon espace</Link>
            </Button>
          ) : (
            <Button asChild variant="secondary" size="sm">
              <Link to="/connexion">Se connecter</Link>
            </Button>
          )}
        </nav>
      </header>
      <main id="contenu" className="flex-1">
        <Outlet />
      </main>
      <Footer />
    </div>
  );
}
