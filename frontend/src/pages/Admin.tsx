import { ArrowUpRight } from "lucide-react";

import { API_URL } from "@/api/client";
import { useAdminSummary, useMe } from "@/api/queries";
import { Button } from "@/components/ui/button";
import { Badge, EmptyState, Page, PageLoader, PageTitle, Stat } from "@/components/ui/misc";
import { deadline, euros, shortDay } from "@/lib/format";

/** Pages of the back-office the administrator uses most, below its address (me.admin_url). */
const SHORTCUTS = [
  { label: "Menus", path: "snippets/ordering/weeklymenu/" },
  { label: "Comptes", path: "users/" },
  { label: "Traiteurs", path: "snippets/catalogue/provider/" },
  { label: "Points relais", path: "snippets/ordering/collectionpoint/" },
  { label: "Signalements", path: "snippets/ordering/issue/" },
  { label: "Récap par étudiant", path: "cabas/etudiants/" },
  { label: "Prix fixe", path: "snippets/catalogue/pricingsettings/" },
];

/**
 * Home page of the administrator: 4 key figures and the doors of the back-office.
 * The administrator does not order (no "Ma semaine", no "Mes commandes").
 * The back-office opens with the session of the app: no second login.
 */
export default function AdminPage() {
  const me = useMe();
  const summary = useAdminSummary();

  if (summary.isPending || !me.data) return <PageLoader />;
  if (summary.isError) {
    return (
      <Page>
        <EmptyState title="Espace réservé à l'équipe">{summary.error.message}</EmptyState>
      </Page>
    );
  }

  const data = summary.data;
  // Same address as the app (see vite.config.ts): the session cookie also opens the back-office.
  const backOffice = `${API_URL}${me.data.admin_url ?? "/cms/"}`;
  const reached = data.dishes_ordered >= data.min_dishes;

  return (
    <Page>
      <PageTitle
        intro={
          data.menu
            ? `Semaine du ${shortDay(data.menu.week_start)} · commandes jusqu'au ${deadline(data.menu.order_deadline)}`
            : "Aucun menu publié."
        }
      >
        Administration
      </PageTitle>

      <div className="mt-8 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Stat value={data.orders_count} label={`commande${data.orders_count > 1 ? "s" : ""} · ${euros(data.revenue_total)}`} />
        {data.min_dishes > 0 ? (
          <Stat value={`${data.dishes_ordered} / ${data.min_dishes}`} label={reached ? "plats · seuil atteint" : "plats · seuil non atteint"} />
        ) : (
          <Stat value={data.dishes_ordered} label={`plat${data.dishes_ordered > 1 ? "s" : ""} commandé${data.dishes_ordered > 1 ? "s" : ""}`} />
        )}
        <Stat value={data.students_count} label={`étudiant${data.students_count > 1 ? "s" : ""}`} />
        <Stat value={data.open_issues_count} label="à traiter" />
      </div>

      {/* The money of the week: fixed price paid by the students vs real cost paid to the caterer. */}
      <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-3">
        <Stat value={euros(data.revenue_total)} label="payé par les étudiants" />
        <Stat value={euros(data.cost_total)} label="à payer au traiteur" />
        <Stat
          value={euros(data.margin_total)}
          label={Number(data.margin_total) < 0 ? "différence à la charge de Cabas" : "différence gagnée par Cabas"}
        />
      </div>

      <div className="mt-8 flex flex-col gap-4">
        <Button asChild size="lg" className="self-start">
          <a href={`${backOffice}cabas/tableau-de-bord/`}>
            Ouvrir le back-office
            <ArrowUpRight aria-hidden />
          </a>
        </Button>
        <ul className="flex flex-wrap gap-2" aria-label="Raccourcis du back-office">
          {SHORTCUTS.map(({ label, path }) => (
            <li key={path}>
              <Button asChild variant="secondary" size="sm">
                <a href={`${backOffice}${path}`}>
                  {label}
                  {label === "Menus" && data.menus_to_publish > 0 && <Badge tone="bleu">{data.menus_to_publish} à publier</Badge>}
                  {label === "Signalements" && data.open_issues_count > 0 && <Badge tone="rouge">{data.open_issues_count}</Badge>}
                </a>
              </Button>
            </li>
          ))}
        </ul>
      </div>
    </Page>
  );
}
