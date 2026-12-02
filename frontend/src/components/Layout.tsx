import { ChefHat, ExternalLink, LogOut, ReceiptText, ShoppingBag, UserRound } from "lucide-react";
import { Link, Navigate, NavLink, Outlet, useLocation } from "react-router";

import { usePages, useMe, type Me } from "@/api/queries";
import { Logo } from "@/components/Logo";
import { Button } from "@/components/ui/button";
import { PageLoader } from "@/components/ui/misc";
import { useLogout } from "@/hooks/useLogout";
import { cn } from "@/lib/utils";

function navItems(me: Me) {
  const items = [
    { to: "/semaine", label: "Ma semaine", Icon: ShoppingBag },
    { to: "/commandes", label: "Mes commandes", Icon: ReceiptText },
    { to: "/profil", label: "Profil", Icon: UserRound },
  ];
  if (me.role === "provider" || me.role === "admin") {
    items.push({ to: "/prestataire", label: "Prestataire", Icon: ChefHat });
  }
  return items;
}

function Footer({ bottomNav = false }: { bottomNav?: boolean }) {
  const pages = usePages();
  const links = (pages.data ?? []).filter((page) => page.show_in_footer);
  return (
    <footer className={cn("mt-16 border-t border-ligne-forte", bottomNav && "pb-20 md:pb-0")}>
      <div className="mx-auto flex max-w-6xl flex-col gap-4 px-4 py-8 text-sm text-encre-douce sm:flex-row sm:items-center sm:justify-between">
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

  const items = navItems(me.data);
  return (
    <div className="flex min-h-dvh flex-col">
      <header className="sticky top-0 z-30 border-b border-ligne-forte bg-givre/95 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-4">
          <Link to="/semaine" aria-label="Cabas, ma semaine">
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
                        "rounded-control px-3 py-2 text-[0.9375rem] font-semibold hover:bg-basilic-clair",
                        isActive && "bg-encre text-givre hover:bg-encre",
                      )
                    }
                  >
                    {label}
                  </NavLink>
                </li>
              ))}
              {me.data.admin_url && (
                <li>
                  <a
                    href={me.data.admin_url}
                    className="inline-flex items-center gap-1 rounded-control px-3 py-2 text-[0.9375rem] font-semibold hover:bg-basilic-clair"
                  >
                    Back-office
                    <ExternalLink className="size-4" aria-hidden />
                  </a>
                </li>
              )}
            </ul>
          </nav>
          <div className="flex items-center gap-2">
            <span className="hidden text-sm text-encre-douce lg:inline">{me.data.first_name || me.data.email}</span>
            <Button variant="ghost" size="sm" onClick={doLogout}>
              <LogOut aria-hidden />
              <span className="hidden sm:inline">Se déconnecter</span>
              <span className="sr-only sm:hidden">Se déconnecter</span>
            </Button>
          </div>
        </div>
      </header>

      <main id="contenu" className="flex-1">
        <Outlet />
      </main>
      <Footer bottomNav />

      <nav
        aria-label="Navigation principale"
        className="fixed inset-x-0 bottom-0 z-30 border-t border-ligne-forte bg-papier pb-[env(safe-area-inset-bottom)] md:hidden"
      >
        <ul className="grid" style={{ gridTemplateColumns: `repeat(${items.length}, minmax(0, 1fr))` }}>
          {items.map(({ to, label, Icon }) => (
            <li key={to}>
              <NavLink
                to={to}
                className={({ isActive }) =>
                  cn(
                    "flex flex-col items-center gap-0.5 py-2.5 text-xs font-semibold text-encre-douce",
                    isActive && "text-encre",
                  )
                }
              >
                {({ isActive }) => (
                  <>
                    <span className={cn("rounded-full px-4 py-1", isActive && "bg-curcuma")}>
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
      <header className="mx-auto flex h-16 w-full max-w-6xl items-center justify-between gap-4 px-4">
        <Link to="/" aria-label="Cabas, accueil">
          <Logo />
        </Link>
        <nav aria-label="Compte" className="flex items-center gap-2">
          {me.data ? (
            <Button asChild size="sm">
              <Link to="/semaine">Ouvrir mon cabas</Link>
            </Button>
          ) : (
            <>
              <Button asChild variant="ghost" size="sm">
                <Link to="/connexion">Se connecter</Link>
              </Button>
              <Button asChild size="sm" className="hidden sm:inline-flex">
                <Link to="/inscription">Créer un compte</Link>
              </Button>
            </>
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
