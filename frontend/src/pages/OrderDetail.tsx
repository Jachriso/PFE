import { CircleCheck, MapPin } from "lucide-react";
import { Link, useLocation, useParams } from "react-router";
import { toast } from "sonner";

import { ApiError } from "@/api/client";
import { useCancelOrder, useOrder } from "@/api/queries";
import { OrderTracker } from "@/components/OrderTracker";
import { Button } from "@/components/ui/button";
import { Badge, Card, EmptyState, Notice, Page, PageLoader, PageTitle } from "@/components/ui/misc";
import { deadline, euros, longDay, shortDay } from "@/lib/format";

/**
 * One order: shown right after the payment (recap + pickup code) and from "Mes commandes".
 * Dishes, point relais, pickup day of each dish, total, and the 4 steps of the tracking.
 */
export default function OrderDetailPage() {
  const { id = "" } = useParams();
  const location = useLocation();
  const order = useOrder(Number(id));
  const cancel = useCancelOrder();
  const justPaid = Boolean((location.state as { justPaid?: boolean } | null)?.justPaid);

  if (order.isPending) return <PageLoader />;
  if (order.isError) {
    return (
      <Page>
        <EmptyState title="Commande introuvable">
          <Button asChild className="mt-4">
            <Link to="/commandes">Mes commandes</Link>
          </Button>
        </EmptyState>
      </Page>
    );
  }

  const data = order.data;
  const cancelled = data.status === "cancelled";
  const point = data.collection_point;

  function onCancel() {
    if (!window.confirm("Annuler cette commande ? Elle sera remboursée.")) return;
    cancel.mutate(data.id, {
      onSuccess: () => toast.success("Commande annulée, paiement remboursé."),
      onError: (error) => toast.error(error instanceof ApiError ? error.message : "L'annulation n'a pas abouti."),
    });
  }

  return (
    <Page>
      {justPaid && !cancelled ? (
        <PageTitle intro={`Commande n°${data.id} · semaine du ${shortDay(data.menu.week_start)}`}>
          <span className="inline-flex items-center gap-3">
            <CircleCheck className="size-10 shrink-0" aria-hidden />
            Commande payée
          </span>
        </PageTitle>
      ) : (
        <PageTitle intro={`Semaine du ${shortDay(data.menu.week_start)}`}>Commande n°{data.id}</PageTitle>
      )}

      <div className="mt-8 flex flex-col gap-5">
        {cancelled ? (
          // The label says why and what happens to the money: "Annulée : moins de 4 plats… Paiement remboursé."
          <Notice tone="rouge">
            <p className="font-semibold">{data.tracking.label}</p>
          </Notice>
        ) : (
          <>
            <Card className="flex flex-col items-center gap-2 bg-bleu text-center">
              <p className="text-sm font-semibold">Code de retrait</p>
              <p className="display tabular text-5xl tracking-[0.2em]" aria-label={`Code ${data.pickup_code.split("").join(" ")}`}>
                {data.pickup_code || "–"}
              </p>
              <p className="text-sm">À donner au point relais.</p>
            </Card>

            <Card>
              <OrderTracker step={data.tracking.step} />
              {data.tracking.step === 1 && (
                <p className="mt-4 text-sm text-encre-douce">
                  {data.menu.min_dishes
                    ? `Confirmée après le ${deadline(data.menu.order_deadline)} si ${data.menu.min_dishes} plats sont commandés. Sinon vous êtes remboursé.`
                    : `Confirmée après le ${deadline(data.menu.order_deadline)}, date limite des commandes.`}
                </p>
              )}
            </Card>
          </>
        )}

        <Card className="flex flex-col gap-4">
          <h2 className="condensed text-xl font-bold">Vos plats</h2>
          <ul className="flex flex-col divide-y divide-ligne">
            {data.lines.map((line) => (
              <li key={line.id} className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 py-3 first:pt-0 last:pb-0">
                <span>
                  <span className="font-semibold">
                    {line.quantity} × {line.dish_name}
                  </span>
                  {!cancelled && (
                    <span className="block text-sm text-encre-douce">
                      Retrait {longDay(line.pickup_date)}
                      {line.pickup_window ? `, ${line.pickup_window}` : ""}
                    </span>
                  )}
                </span>
                <span className="flex items-center gap-3">
                  {!cancelled && <Badge tone={line.tracking.step >= 3 ? "bleu" : "neutre"}>{line.tracking.label}</Badge>}
                  <span className="tabular">{euros(line.line_total)}</span>
                </span>
              </li>
            ))}
          </ul>
          {Number(data.delivery_fee) > 0 && (
            <p className="flex justify-between text-sm text-encre-douce">
              <span>Livraison à domicile</span>
              <span className="tabular">{euros(data.delivery_fee)}</span>
            </p>
          )}
          <p className="flex items-baseline justify-between gap-3 border-t border-ligne pt-3">
            <span className="condensed text-xl font-bold">Total</span>
            <span className="text-right">
              <span className="tabular text-xl font-bold">{euros(data.total)}</span>
              <span className="block text-sm text-encre-douce">{data.payment_status_label} · paiement de démonstration</span>
            </span>
          </p>
        </Card>

        {!cancelled && (
          <Card className="flex items-start gap-3">
            <MapPin className="mt-0.5 size-5 shrink-0 text-rouge-fonce" aria-hidden />
            {point ? (
              <div>
                <h2 className="font-bold">{point.name}</h2>
                <p className="text-encre-douce">
                  {point.address}, {point.postal_code} {point.city}
                </p>
                {point.instructions && <p className="mt-1 text-sm text-encre-douce">{point.instructions}</p>}
              </div>
            ) : (
              <div>
                <h2 className="font-bold">Livraison à domicile</h2>
                <p className="text-encre-douce">{data.delivery_address}</p>
              </div>
            )}
          </Card>
        )}

        <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <Button asChild size="lg">
            <Link to="/commandes">Mes commandes</Link>
          </Button>
          {data.can_cancel && (
            <Button variant="danger" onClick={onCancel} loading={cancel.isPending}>
              Annuler et être remboursé
            </Button>
          )}
        </div>
        {data.can_cancel && (
          <p className="text-sm text-encre-douce">Annulable jusqu'au {deadline(data.menu.order_deadline)}.</p>
        )}
      </div>
    </Page>
  );
}
