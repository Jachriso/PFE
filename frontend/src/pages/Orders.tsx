import { AlertCircle } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link } from "react-router";
import { toast } from "sonner";

import { ApiError, type Schemas } from "@/api/client";
import { useCancelOrder, useOrders, useRateDish, useRatings, useReportIssue, type Order } from "@/api/queries";
import { StarRating } from "@/components/StarRating";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogTrigger } from "@/components/ui/dialog";
import { Field, Select, Textarea } from "@/components/ui/form";
import { Badge, EmptyState, PageLoader } from "@/components/ui/misc";
import { deadline, euros, longDay, shortDay } from "@/lib/format";

const TRACKING_TONE = {
  editable: "curcuma",
  preparing: "neutre",
  today: "basilic",
  delivered: "basilic",
  cancelled: "piment",
} as const;

const ISSUE_CATEGORIES: { value: Schemas["IssueCategoryEnum"]; label: string }[] = [
  { value: "missing", label: "Plat manquant ou erroné" },
  { value: "quality", label: "Qualité, goût, quantité" },
  { value: "delivery", label: "Retard ou problème de retrait" },
  { value: "allergen", label: "Allergène ou étiquetage" },
  { value: "other", label: "Autre" },
];

export default function OrdersPage() {
  const orders = useOrders();
  const ratings = useRatings();

  if (orders.isPending) return <PageLoader />;
  const myRatings = new Map((ratings.data ?? []).map((rating) => [rating.dish_id, rating.stars]));

  return (
    <div className="mx-auto max-w-3xl px-4 pt-8 pb-28">
      <h1 className="display text-[2.75rem] sm:text-[4rem]">Mes commandes</h1>
      {orders.isError && <EmptyState title="Vos commandes ne se sont pas chargées">Rechargez la page.</EmptyState>}
      {orders.data?.length === 0 && (
        <div className="mt-8">
          <EmptyState title="Pas encore de commande">
            <p>Le menu de la semaine vous attend.</p>
            <Button asChild className="mt-4">
              <Link to="/semaine">Choisir mes plats</Link>
            </Button>
          </EmptyState>
        </div>
      )}
      <div className="mt-8 flex flex-col gap-6">
        {orders.data?.map((order) => (
          <OrderTicket key={order.id} order={order} myRatings={myRatings} />
        ))}
      </div>
    </div>
  );
}

/** "Retrait le lundi 7 décembre, 18h – 20h" for the slot of a line. */
function slotLabel(order: Order, slot: number) {
  const found = order.menu.slots.find((s) => s.number === slot) ?? order.menu.slots[0];
  if (!found) return "";
  const verb = order.tracking.code === "delivered" ? "Remis" : "Retrait";
  return `${verb} le ${longDay(found.date)}, ${found.window}`;
}

function OrderTicket({ order, myRatings }: { order: Order; myRatings: Map<number, number> }) {
  const cancel = useCancelOrder();
  const rate = useRateDish();
  // Stars fill at once; the server answer confirms (or the toast reports an error).
  const [localRatings, setLocalRatings] = useState<Record<number, number>>({});
  const cancelled = order.status === "cancelled";
  const place = order.collection_point
    ? `${order.collection_point.name}, ${order.collection_point.address}, ${order.collection_point.postal_code} ${order.collection_point.city}`
    : order.delivery_address;

  function onRate(dishId: number, stars: number) {
    setLocalRatings((current) => ({ ...current, [dishId]: stars }));
    rate.mutate(
      { dish_id: dishId, stars },
      {
        onSuccess: () => toast.success("Merci, votre note est enregistrée."),
        onError: (error) => {
          setLocalRatings((current) => {
            const next = { ...current };
            delete next[dishId];
            return next;
          });
          toast.error(error instanceof ApiError ? error.message : "La note n'est pas enregistrée.");
        },
      },
    );
  }

  function onCancel() {
    if (!window.confirm("Annuler cette commande ?")) return;
    cancel.mutate(order.id, {
      onSuccess: () => toast.success("Commande annulée."),
      onError: (error) => toast.error(error instanceof ApiError ? error.message : "L'annulation n'a pas abouti."),
    });
  }

  return (
    <article
      className="rounded-label border border-ligne-forte bg-papier"
      aria-labelledby={`order-${order.id}`}
    >
      <header className="flex flex-wrap items-start justify-between gap-3 border-b border-dashed border-ligne-forte p-5">
        <div>
          <h2 id={`order-${order.id}`} className="condensed text-2xl font-bold">
            Semaine du {shortDay(order.menu.week_start)}
          </h2>
          <p className="text-sm text-encre-douce">Commande n°{order.id}</p>
        </div>
        <Badge tone={TRACKING_TONE[order.tracking.code]}>{order.tracking.label}</Badge>
      </header>

      <div className="flex flex-col gap-4 p-5">
        {!cancelled && (
          <p className="text-sm">
            <span className="font-semibold">
              {order.delivery_mode === "pickup" ? "Point relais" : "Livraison à domicile"}
            </span>
            <br />
            <span className="text-encre-douce">{place}</span>
          </p>
        )}

        <ul className="flex flex-col divide-y divide-ligne">
          {order.lines.map((line) => (
            <li key={line.id} className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 py-2.5">
              <span>
                <span className="tabular font-bold">{line.quantity} plat{line.quantity > 1 ? "s" : ""} ×</span>{" "}
                {line.dish_name}
                {!cancelled && (
                  <span className="block text-sm text-encre-douce">
                    {slotLabel(order, line.slot ?? 1)}
                  </span>
                )}
              </span>
              <span className="flex items-center gap-4">
                {order.can_rate && (
                  <StarRating
                    label={`Votre note pour ${line.dish_name}`}
                    value={localRatings[line.dish_id] ?? myRatings.get(line.dish_id) ?? null}
                    onChange={(stars) => onRate(line.dish_id, stars)}
                    disabled={rate.isPending}
                  />
                )}
                <span className="tabular text-sm">{euros(line.line_total)}</span>
              </span>
            </li>
          ))}
          {Number(order.delivery_fee) > 0 && (
            <li className="flex justify-between py-2.5 text-sm text-encre-douce">
              <span>Livraison à domicile</span>
              <span className="tabular">{euros(order.delivery_fee)}</span>
            </li>
          )}
        </ul>

        {order.can_rate && (
          <p className="text-sm text-encre-douce">Notez vos plats : vos prochaines recommandations en tiennent compte.</p>
        )}

        <div className="flex flex-wrap items-baseline justify-between gap-3">
          <p className="condensed text-xl font-bold">
            Total <span className="tabular">{euros(order.total)}</span>
          </p>
          <p className="text-sm text-encre-douce">Paiement : {order.payment_status_label.toLowerCase()}</p>
        </div>

        {order.issues.map((issue) => (
          <div key={issue.id} className="flex gap-2 rounded-label bg-givre p-3 text-sm">
            <AlertCircle className="mt-0.5 size-4 shrink-0 text-piment" aria-hidden />
            <div>
              <p className="font-semibold">
                {issue.category_label} : {issue.status_label.toLowerCase()}
              </p>
              <p className="text-encre-douce">{issue.message}</p>
              {issue.admin_response && <p className="mt-1">Réponse de l'équipe : {issue.admin_response}</p>}
            </div>
          </div>
        ))}

        <div className="flex flex-wrap gap-2">
          {order.can_edit && (
            <>
              <Button asChild variant="secondary" size="sm">
                <Link to="/semaine">Modifier</Link>
              </Button>
              <Button variant="danger" size="sm" onClick={onCancel} loading={cancel.isPending}>
                Annuler la commande
              </Button>
            </>
          )}
          {!cancelled && <ReportIssue orderId={order.id} />}
        </div>
        {order.can_edit && (
          <p className="text-xs text-encre-douce">Modifiable jusqu'au {deadline(order.menu.order_deadline)}.</p>
        )}
      </div>
    </article>
  );
}

function ReportIssue({ orderId }: { orderId: number }) {
  const report = useReportIssue();
  const [open, setOpen] = useState(false);
  const [category, setCategory] = useState<Schemas["IssueCategoryEnum"]>("missing");
  const [message, setMessage] = useState("");

  function submit(event: FormEvent) {
    event.preventDefault();
    report.mutate(
      { orderId, category, message },
      {
        onSuccess: () => {
          toast.success("Signalement envoyé à l'équipe.");
          setOpen(false);
          setMessage("");
        },
      },
    );
  }

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button variant="ghost" size="sm">
          Signaler un problème
        </Button>
      </DialogTrigger>
      <DialogContent title="Signaler un problème" description="L'équipe Cabas vous répond dans votre historique.">
        <form onSubmit={submit} className="flex flex-col gap-4">
          <Field label="Type de problème" htmlFor="issue-category">
            <Select
              id="issue-category"
              value={category}
              onChange={(e) => setCategory(e.target.value as Schemas["IssueCategoryEnum"])}
            >
              {ISSUE_CATEGORIES.map((c) => (
                <option key={c.value} value={c.value}>
                  {c.label}
                </option>
              ))}
            </Select>
          </Field>
          <Field
            label="Que s'est-il passé ?"
            htmlFor="issue-message"
            error={report.error instanceof ApiError ? report.error.message : undefined}
          >
            <Textarea id="issue-message" required value={message} onChange={(e) => setMessage(e.target.value)} />
          </Field>
          <Button type="submit" loading={report.isPending} disabled={message.trim().length < 3}>
            Envoyer le signalement
          </Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}
