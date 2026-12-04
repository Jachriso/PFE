import { Download } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { ApiError } from "@/api/client";
import { downloadExport, useProduction, useProviderMenus, type ProviderMenu } from "@/api/queries";
import { Button } from "@/components/ui/button";
import { Badge, EmptyState, PageLoader } from "@/components/ui/misc";
import { deadline, longDay, plural, shortDay } from "@/lib/format";
import { cn } from "@/lib/utils";

const STATUS_TONE = {
  draft: "neutre",
  published: "curcuma",
  sent: "basilic",
  cancelled: "neutre",
  archived: "neutre",
} as const;
const STATUS_LABEL = {
  draft: "Brouillon",
  published: "Commandes ouvertes",
  sent: "Envoyé",
  cancelled: "Annulé (seuil non atteint)",
  archived: "Archivé",
};

/** Space of the provider: the grouped order of each week, to cook and to hand out. */
export default function ProviderPage() {
  const menus = useProviderMenus();
  const [selectedId, setSelectedId] = useState<number | undefined>();
  const selected = menus.data?.find((m) => m.id === selectedId) ?? menus.data?.[0];
  const production = useProduction(selected?.id);

  if (menus.isPending) return <PageLoader />;
  if (menus.isError) {
    return (
      <div className="mx-auto max-w-6xl px-4 py-10">
        <EmptyState title="Espace réservé">{menus.error.message}</EmptyState>
      </div>
    );
  }

  async function download(menu: ProviderMenu, kind: "production" | "distribution") {
    try {
      await downloadExport(menu.id, kind, menu.week_start);
    } catch (error) {
      toast.error(error instanceof ApiError ? error.message : "Le fichier n'a pas pu être téléchargé.");
    }
  }

  return (
    <div className="mx-auto max-w-6xl px-4 pt-8 pb-28">
      <h1 className="display text-[2.75rem] sm:text-[4rem]">Commandes groupées</h1>
      <p className="mt-3 max-w-[40rem] text-lg text-encre-douce">
        Les plats (de 5 portions) à cuisiner chaque semaine, répartis par créneau et par point relais, et la liste de remise des sacs.
      </p>

      {menus.data.length === 0 ? (
        <div className="mt-8">
          <EmptyState title="Aucun menu publié">Les semaines apparaissent ici dès que l'équipe Cabas publie un menu.</EmptyState>
        </div>
      ) : (
        <>
          <nav aria-label="Semaines" className="mt-8 flex gap-2 overflow-x-auto pb-2">
            {menus.data.map((menu) => (
              <button
                key={menu.id}
                type="button"
                onClick={() => setSelectedId(menu.id)}
                aria-current={menu.id === selected?.id ? "true" : undefined}
                className={cn(
                  "flex shrink-0 flex-col items-start rounded-label border px-4 py-2.5 text-left",
                  menu.id === selected?.id ? "border-encre bg-encre text-givre" : "border-ligne-forte bg-papier hover:border-encre",
                )}
              >
                <span className="condensed font-bold">Semaine du {shortDay(menu.week_start)}</span>
                <span className="text-sm opacity-80">{plural(menu.orders_count, "commande")}</span>
              </button>
            ))}
          </nav>

          {selected && (
            <section className="mt-8 flex flex-col gap-8" aria-label={`Semaine du ${shortDay(selected.week_start)}`}>
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div className="flex flex-col gap-1">
                  <Badge tone={STATUS_TONE[selected.status ?? "draft"]} className="self-start">
                    {STATUS_LABEL[selected.status ?? "draft"]}
                  </Badge>
                  <p className="mt-2">
                    Commandes jusqu'au {deadline(selected.order_deadline)}.{" "}
                    {selected.slots.map((slot) => (
                      <span key={slot.number}>
                        Créneau {slot.number} : {longDay(slot.date)}, {slot.window}.{" "}
                      </span>
                    ))}
                  </p>
                  {production.data && (
                    <>
                      <p className="condensed text-2xl font-bold">
                        {plural(production.data.dishes_total, "plat")} ({production.data.portions_total} portions) pour{" "}
                        {plural(production.data.orders_count, "commande")}
                      </p>
                      <p className={production.data.threshold_reached ? "text-basilic-fonce" : "text-encre-douce"}>
                        {production.data.threshold_reached
                          ? `Seuil de ${production.data.min_dishes} plats atteint : la semaine est confirmée.`
                          : `Seuil de ${production.data.min_dishes} plats pas encore atteint.`}
                      </p>
                    </>
                  )}
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button variant="secondary" onClick={() => download(selected, "production")}>
                    <Download aria-hidden />
                    Bon de production
                  </Button>
                  <Button variant="secondary" onClick={() => download(selected, "distribution")}>
                    <Download aria-hidden />
                    Liste de remise
                  </Button>
                </div>
              </div>

              {production.isPending && <PageLoader />}
              {production.data && (
                <>
                  <div className="overflow-x-auto rounded-label border border-ligne-forte bg-papier">
                    <table className="w-full min-w-[40rem] text-sm">
                      <caption className="sr-only">Plats de 5 portions par plat, par créneau et par point relais</caption>
                      <thead>
                        <tr className="border-b border-ligne-forte text-left">
                          <th scope="col" className="p-3 font-semibold">Plat</th>
                          <th scope="col" className="p-3 text-right font-semibold">Plats</th>
                          <th scope="col" className="p-3 text-right font-semibold">Portions</th>
                          <th scope="col" className="p-3 text-right font-semibold">Créneau 1</th>
                          <th scope="col" className="p-3 text-right font-semibold">Créneau 2</th>
                          {production.data.points.map((point) => (
                            <th key={point.id} scope="col" className="p-3 text-right font-semibold">
                              {point.name}
                            </th>
                          ))}
                          <th scope="col" className="p-3 text-right font-semibold">À domicile</th>
                        </tr>
                      </thead>
                      <tbody>
                        {production.data.dishes.map((dish) => (
                          <tr key={dish.dish_id} className="border-b border-ligne last:border-0">
                            <th scope="row" className="p-3 text-left font-medium">{dish.dish_name}</th>
                            <td className="tabular p-3 text-right text-base font-bold">{dish.total_dishes}</td>
                            <td className="tabular p-3 text-right">{dish.total_portions}</td>
                            <td className="tabular p-3 text-right">{dish.slot_1 || "–"}</td>
                            <td className="tabular p-3 text-right">{dish.slot_2 || "–"}</td>
                            {dish.by_point_list.map((count, index) => (
                              <td key={production.data.points[index].id} className="tabular p-3 text-right">
                                {count || "–"}
                              </td>
                            ))}
                            <td className="tabular p-3 text-right">{dish.home || "–"}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>

                  <div className="grid gap-4 md:grid-cols-2">
                    {production.data.distribution.map((group) => (
                      <section key={group.group} className="rounded-label border border-ligne-forte bg-papier p-4">
                        <h2 className="condensed text-xl font-bold">{group.group}</h2>
                        <p className="text-sm text-encre-douce">{plural(group.orders.length, "sac")} à préparer</p>
                        <ul className="mt-3 flex flex-col divide-y divide-ligne text-sm">
                          {group.orders.map((o) => (
                            <li key={o.order_id} className="py-2">
                              <p className="font-semibold">
                                N°{o.order_id}, {o.student}
                                {o.phone && <span className="font-normal text-encre-douce"> ({o.phone})</span>}
                              </p>
                              {o.address && <p className="text-encre-douce">{o.address}</p>}
                              <p>{o.content}</p>
                            </li>
                          ))}
                        </ul>
                      </section>
                    ))}
                  </div>
                </>
              )}
            </section>
          )}
        </>
      )}
    </div>
  );
}
