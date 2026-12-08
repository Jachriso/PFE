import { Check, Download, MapPin, Undo2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { ApiError, type Schemas } from "@/api/client";
import {
  downloadExport,
  useMarkReady,
  useProviderMenus,
  useSchedule,
  useSetLineStatus,
  type ProviderMenu,
  type Schedule,
  type ScheduleDay,
  type SchedulePoint,
} from "@/api/queries";
import { Button } from "@/components/ui/button";
import { Badge, Card, EmptyState, Notice, Page, PageLoader, PageTitle, Stat } from "@/components/ui/misc";
import { deadline, longDay, plural, shortDay } from "@/lib/format";
import { cn } from "@/lib/utils";

type MenuStatus = Schemas["MenuStatusEnum"];

const STATUS: Record<MenuStatus, { label: string; tone: "neutre" | "bleu" | "rouge" | "plein" }> = {
  draft: { label: "Brouillon", tone: "neutre" },
  published: { label: "Commandes ouvertes", tone: "neutre" },
  sent: { label: "Confirmé : à préparer", tone: "bleu" },
  cancelled: { label: "Annulé", tone: "rouge" },
  archived: { label: "Terminé", tone: "plein" },
};

const errorText = (error: unknown) => (error instanceof ApiError ? error.message : "L'action n'a pas abouti.");

/**
 * Space of the caterer: the orders received, as they are prepared and handed over.
 * Pickup day → point relais → dishes to cook ("Prêt") and students to serve ("Remis").
 * The caterer does not order: this page is the only one, with the profile.
 */
export default function ProviderPage() {
  const menus = useProviderMenus();
  const [selectedId, setSelectedId] = useState<number | undefined>();
  // By default, the week to prepare now (confirmed), else the most recent one.
  const selected =
    menus.data?.find((menu) => menu.id === selectedId) ??
    menus.data?.find((menu) => menu.status === "sent") ??
    menus.data?.[0];
  const schedule = useSchedule(selected?.id);

  if (menus.isPending) return <PageLoader />;
  if (menus.isError) {
    return (
      <Page>
        <EmptyState title="Espace réservé aux traiteurs">{menus.error.message}</EmptyState>
      </Page>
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
    <Page wide>
      <PageTitle>Commandes reçues</PageTitle>

      {menus.data.length === 0 || !selected ? (
        <div className="mt-8">
          <EmptyState title="Aucune semaine pour l'instant" />
        </div>
      ) : (
        <>
          <nav aria-label="Semaines" className="mt-6 flex gap-2 overflow-x-auto pb-2">
            {menus.data.map((menu) => (
              <button
                key={menu.id}
                type="button"
                onClick={() => setSelectedId(menu.id)}
                aria-current={menu.id === selected.id ? "true" : undefined}
                className={cn(
                  "flex min-h-14 shrink-0 flex-col items-start justify-center rounded-label border px-4 py-2 text-left",
                  menu.id === selected.id ? "border-encre bg-bleu" : "border-ligne-forte bg-papier hover:bg-bleu-clair",
                )}
              >
                <span className="font-bold">Semaine du {shortDay(menu.week_start)}</span>
                <span className="text-sm">
                  {STATUS[menu.status ?? "draft"].label} · {plural(menu.dishes_total, "plat")}
                </span>
              </button>
            ))}
          </nav>

          {schedule.isPending && <PageLoader />}
          {schedule.isError && <EmptyState title="Les commandes ne se sont pas chargées">Rechargez la page.</EmptyState>}
          {schedule.data && <WeekSchedule key={selected.id} menu={selected} schedule={schedule.data} />}

          <div className="mt-10 flex flex-wrap gap-2">
            <Button variant="secondary" onClick={() => download(selected, "production")}>
              <Download aria-hidden />
              Bon de production
            </Button>
            <Button variant="secondary" onClick={() => download(selected, "distribution")}>
              <Download aria-hidden />
              Liste de remise
            </Button>
          </div>
        </>
      )}
    </Page>
  );
}

function WeekSchedule({ menu, schedule }: { menu: ProviderMenu; schedule: Schedule }) {
  const status = menu.status ?? "draft";
  const ready = schedule.days.reduce((sum, day) => sum + day.ready_total, 0);
  const pickedUp = schedule.days.reduce((sum, day) => sum + day.picked_up_total, 0);
  const days = schedule.days.filter((day) => day.dishes_total > 0);

  return (
    <section className="mt-6 flex flex-col gap-8" aria-label={`Semaine du ${shortDay(menu.week_start)}`}>
      <div className="flex flex-col gap-4">
        <Badge tone={STATUS[status].tone} className="self-start">
          {STATUS[status].label}
        </Badge>
        {status === "published" && (
          <Notice>
            Commandes ouvertes jusqu'au {deadline(menu.order_deadline)}. Vous préparez ensuite
            {menu.min_dishes ? `, si ${menu.min_dishes} plats sont commandés` : " tous les plats commandés"}.
          </Notice>
        )}
        {status === "cancelled" && (
          <Notice tone="rouge" title="Semaine annulée">
            Cette semaine est annulée : rien à préparer.
          </Notice>
        )}
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Stat value={schedule.orders_count} label={schedule.orders_count > 1 ? "commandes" : "commande"} />
          <Stat value={schedule.dishes_total} label={`plats · ${schedule.dishes_total * 5} portions`} />
          <Stat value={`${ready} / ${schedule.dishes_total}`} label="prêts" />
          <Stat value={`${pickedUp} / ${schedule.dishes_total}`} label="remis" />
        </div>
      </div>

      {days.length === 0 && status !== "cancelled" && <EmptyState title="Aucun plat commandé pour l'instant" />}
      {days.map((day) => (
        <DaySchedule key={day.slot} menuId={menu.id} day={day} canUpdate={schedule.can_update} />
      ))}
    </section>
  );
}

function DaySchedule({ menuId, day, canUpdate }: { menuId: number; day: ScheduleDay; canUpdate: boolean }) {
  return (
    <section aria-labelledby={`day-${day.slot}`} className="flex flex-col gap-4">
      <header className="flex flex-wrap items-baseline justify-between gap-2 border-b border-ligne pb-2">
        <h2 id={`day-${day.slot}`} className="condensed text-2xl font-bold first-letter:uppercase">
          {longDay(day.date)}
          {day.window && <span className="font-medium text-encre-douce"> · {day.window}</span>}
        </h2>
        <p className="tabular text-sm text-encre-douce">
          {plural(day.dishes_total, "plat")} · {day.ready_total} prêt{day.ready_total > 1 ? "s" : ""} ·{" "}
          {day.picked_up_total} remis
        </p>
      </header>
      <div className="grid gap-5 lg:grid-cols-2">
        {day.points.map((point) => (
          <PointSchedule
            key={point.point_id ?? "home"}
            menuId={menuId}
            slot={day.slot}
            point={point}
            canUpdate={canUpdate}
          />
        ))}
      </div>
    </section>
  );
}

function PointSchedule({
  menuId,
  slot,
  point,
  canUpdate,
}: {
  menuId: number;
  slot: number;
  point: SchedulePoint;
  canUpdate: boolean;
}) {
  const markReady = useMarkReady(menuId);
  const setStatus = useSetLineStatus(menuId);
  const busy = markReady.isPending || setStatus.isPending;
  const onError = (error: unknown) => toast.error(errorText(error));

  return (
    <Card className="flex flex-col gap-5">
      <header className="flex items-start gap-2">
        <MapPin className="mt-1 size-5 shrink-0 text-rouge-fonce" aria-hidden />
        <div>
          <h3 className="condensed text-xl font-bold">{point.name}</h3>
          {point.address && <p className="text-sm text-encre-douce">{point.address}</p>}
        </div>
      </header>

      <div>
        <h4 className="text-sm font-semibold text-encre-douce">À préparer</h4>
        <ul className="mt-2 flex flex-col divide-y divide-ligne">
          {point.dishes.map((dish) => {
            const allReady = dish.ready >= dish.quantity;
            return (
              <li key={dish.dish_id} className="flex min-h-14 items-center justify-between gap-3 py-2">
                <span>
                  <span className="tabular text-lg font-bold">{dish.quantity} ×</span> {dish.dish_name}
                </span>
                {allReady ? (
                  <Badge tone="bleu">
                    <Check className="size-3.5" aria-hidden />
                    Prêt
                  </Badge>
                ) : (
                  // One tap for all the orders of this dish at this point relais. (Home deliveries
                  // have no point: they are marked ready one by one, below.)
                  canUpdate &&
                  point.point_id !== null && (
                    <Button
                      size="sm"
                      disabled={busy}
                      onClick={() =>
                        markReady.mutate({ dish_id: dish.dish_id, slot, collection_point_id: point.point_id }, { onError })
                      }
                    >
                      Prêt
                    </Button>
                  )
                )}
              </li>
            );
          })}
        </ul>
      </div>

      <div>
        <h4 className="text-sm font-semibold text-encre-douce">À remettre</h4>
        <ul className="mt-2 flex flex-col gap-3">
          {point.orders.map((order) => (
            <li key={order.order_id} className="rounded-label bg-fond p-3">
              <p className="flex flex-wrap items-baseline justify-between gap-2">
                <span className="font-semibold">
                  {order.student}
                  {order.phone && <span className="font-normal text-encre-douce"> · {order.phone}</span>}
                </span>
                <span className="text-sm">
                  Code <strong className="tabular tracking-widest">{order.pickup_code || "–"}</strong>
                </span>
              </p>
              {order.address && <p className="text-sm text-encre-douce">{order.address}</p>}
              <ul className="mt-2 flex flex-col gap-2">
                {order.lines.map((line) => (
                  <li key={line.line_id} className="flex min-h-11 items-center justify-between gap-3">
                    <span>
                      {line.quantity} × {line.dish_name}
                    </span>
                    {line.step >= 4 ? (
                      <span className="flex items-center gap-1">
                        <Badge tone="plein">
                          <Check className="size-3.5" aria-hidden />
                          Remis
                        </Badge>
                        {canUpdate && (
                          <Button
                            variant="ghost"
                            size="icon"
                            disabled={busy}
                            aria-label={`Annuler la remise de ${line.dish_name} à ${order.student}`}
                            onClick={() => setStatus.mutate({ lineId: line.line_id, status: "ready" }, { onError })}
                          >
                            <Undo2 aria-hidden />
                          </Button>
                        )}
                      </span>
                    ) : line.step === 3 ? (
                      canUpdate ? (
                        <Button
                          size="sm"
                          disabled={busy}
                          onClick={() => setStatus.mutate({ lineId: line.line_id, status: "picked_up" }, { onError })}
                        >
                          Remis
                        </Button>
                      ) : (
                        <Badge tone="bleu">Prêt</Badge>
                      )
                    ) : canUpdate && point.point_id === null ? (
                      <Button
                        size="sm"
                        variant="secondary"
                        disabled={busy}
                        onClick={() => setStatus.mutate({ lineId: line.line_id, status: "ready" }, { onError })}
                      >
                        Prêt
                      </Button>
                    ) : (
                      <Badge>À préparer</Badge>
                    )}
                  </li>
                ))}
              </ul>
            </li>
          ))}
        </ul>
      </div>
    </Card>
  );
}
