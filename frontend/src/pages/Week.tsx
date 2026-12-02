import { ShoppingBag, Sparkles } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router";
import { toast } from "sonner";

import { ApiError } from "@/api/client";
import {
  type CollectionPoint,
  useCancelOrder,
  useOptions,
  usePlaceOrder,
  useProfile,
  useWeek,
  type Profile,
  type Week,
  type WeekItem,
} from "@/api/queries";
import { CabasMeter } from "@/components/CabasMeter";
import { DishLabel } from "@/components/DishLabel";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogTrigger } from "@/components/ui/dialog";
import { Select } from "@/components/ui/form";
import { EmptyState, PageLoader } from "@/components/ui/misc";
import { deadline, euros, longDay, shortDay, timeLeft, toNumber } from "@/lib/format";
import { cn } from "@/lib/utils";

const MAX_PORTIONS = 14;
type Cart = Record<number, number>;
type Delivery = { mode: "pickup" | "home"; pointId: number | null };

const draftKey = (menuId: number) => `cabas.draft.${menuId}`;

function cartFromOrder(week: Week): Cart {
  const cart: Cart = {};
  for (const line of week.my_order?.lines ?? []) cart[line.menu_item_id] = line.quantity;
  return cart;
}

function sameCart(a: Cart, b: Cart) {
  const keys = new Set([...Object.keys(a), ...Object.keys(b)]);
  return [...keys].every((key) => (a[Number(key)] ?? 0) === (b[Number(key)] ?? 0));
}

export default function WeekPage() {
  const week = useWeek();
  const profile = useProfile();

  if (week.isPending || profile.isPending) return <PageLoader />;
  if (week.isError || profile.isError) {
    return (
      <div className="mx-auto max-w-6xl px-4 py-10">
        <EmptyState title="Le menu ne s'est pas chargé">Vérifiez votre connexion puis rechargez la page.</EmptyState>
      </div>
    );
  }
  if (!week.data.menu) {
    return (
      <div className="mx-auto max-w-6xl px-4 py-10">
        <h1 className="display text-5xl">Ma semaine</h1>
        <EmptyState title="Pas de menu publié pour l'instant">
          L'équipe publie le menu de la semaine suivante avant le week-end. Revenez bientôt.
        </EmptyState>
      </div>
    );
  }
  // Re-mount when the saved order changes, so that the cabas starts from it.
  const stamp = `${week.data.menu.id}-${week.data.my_order?.updated_at ?? "none"}`;
  return <WeekView key={stamp} week={week.data} profile={profile.data} />;
}

function WeekView({ week, profile }: { week: Week; profile: Profile }) {
  const menu = week.menu!;
  const order = week.my_order;
  const options = useOptions();
  const placeOrder = usePlaceOrder();
  const cancelOrder = useCancelOrder();
  const readOnly = !menu.is_open;

  const savedCart = useMemo(() => cartFromOrder(week), [week]);
  const [cart, setCart] = useState<Cart>(() => {
    if (readOnly) return savedCart;
    try {
      const draft = sessionStorage.getItem(draftKey(menu.id));
      if (draft) return JSON.parse(draft) as Cart;
    } catch {
      /* no draft */
    }
    return savedCart;
  });
  const [delivery, setDelivery] = useState<Delivery>(() => ({
    mode: (order?.delivery_mode ?? profile.delivery_mode ?? "pickup") as Delivery["mode"],
    pointId: order?.collection_point?.id ?? profile.collection_point ?? null,
  }));
  const [sheetOpen, setSheetOpen] = useState(false);

  useEffect(() => {
    if (readOnly) return;
    if (sameCart(cart, savedCart)) sessionStorage.removeItem(draftKey(menu.id));
    else sessionStorage.setItem(draftKey(menu.id), JSON.stringify(cart));
  }, [cart, savedCart, menu.id, readOnly]);

  const items = week.items;
  const byId = useMemo(() => new Map(items.map((item) => [item.menu_item_id, item])), [items]);
  const compatible = items.filter((item) => item.compatible);
  const excluded = items.filter((item) => !item.compatible);

  const lines = Object.entries(cart)
    .map(([id, quantity]) => ({ item: byId.get(Number(id)), quantity }))
    .filter((line): line is { item: WeekItem; quantity: number } => Boolean(line.item) && line.quantity > 0);
  const portions = lines.reduce((sum, line) => sum + line.quantity, 0);
  const fee = delivery.mode === "home" && menu.home_delivery_enabled ? toNumber(menu.home_delivery_fee) : 0;
  const total = lines.reduce((sum, line) => sum + line.quantity * toNumber(line.item.unit_price), 0) + fee;
  const dirty = !sameCart(cart, savedCart) || (order !== null && (order.delivery_mode !== delivery.mode ||
    (delivery.mode === "pickup" && order.collection_point?.id !== delivery.pointId)));

  function setQuantity(item: WeekItem, quantity: number) {
    setCart((current) => {
      const others = Object.entries(current).reduce(
        (sum, [id, qty]) => (Number(id) === item.menu_item_id ? sum : sum + qty),
        0,
      );
      const capped = Math.max(0, Math.min(quantity, MAX_PORTIONS - others, item.remaining ?? MAX_PORTIONS));
      return { ...current, [item.menu_item_id]: capped };
    });
  }

  function composeWeek() {
    const next: Cart = {};
    for (const line of week.suggested_basket) next[line.menu_item_id] = line.quantity;
    setCart(next);
    const count = week.suggested_basket.reduce((sum, line) => sum + line.quantity, 0);
    const cost = week.suggested_basket.reduce(
      (sum, line) => sum + line.quantity * toNumber(byId.get(line.menu_item_id)?.unit_price),
      0,
    );
    toast.success(`Semaine composée : ${count} repas pour ${euros(cost)}. Ajustez à votre goût.`);
  }

  function submit() {
    placeOrder.mutate(
      {
        menu_id: menu.id,
        lines: lines.map((line) => ({ menu_item_id: line.item.menu_item_id, quantity: line.quantity })),
        delivery_mode: delivery.mode,
        collection_point_id: delivery.mode === "pickup" ? delivery.pointId : null,
      },
      {
        onSuccess: (saved) => {
          sessionStorage.removeItem(draftKey(menu.id));
          setSheetOpen(false);
          toast.success(order ? "Commande modifiée." : `Commande n°${saved.id} enregistrée.`);
        },
        onError: (error) => toast.error(error instanceof ApiError ? error.message : "La commande n'est pas passée."),
      },
    );
  }

  function cancel() {
    if (!order || !window.confirm("Annuler votre commande de la semaine ?")) return;
    cancelOrder.mutate(order.id, {
      onSuccess: () => {
        setCart({});
        toast.success("Commande annulée.");
      },
      onError: (error) => toast.error(error instanceof ApiError ? error.message : "L'annulation n'a pas abouti."),
    });
  }

  const panelProps = {
    week,
    profile,
    lines,
    portions,
    fee,
    total,
    delivery,
    onDeliveryChange: setDelivery,
    points: options.data?.collection_points ?? [],
    dirty,
    submitting: placeOrder.isPending,
    onSubmit: submit,
    onCancel: cancel,
    cancelling: cancelOrder.isPending,
  };

  return (
    <div className="mx-auto grid max-w-6xl gap-10 px-4 pt-8 pb-40 lg:grid-cols-[minmax(0,1fr)_21rem] lg:pb-12">
      <div className="min-w-0">
        <header className="flex flex-col gap-4">
          <h1 className="display text-[2.75rem] sm:text-[4rem]">Semaine du {shortDay(menu.week_start)}</h1>
          {menu.is_open ? (
            <p className="max-w-[40rem] text-lg">
              Commandez avant le <strong>{deadline(menu.order_deadline)}</strong>{" "}
              <span className="text-encre-douce">({timeLeft(menu.order_deadline)})</span>. Remise le{" "}
              {longDay(menu.delivery_date)}, {menu.delivery_window}.
            </p>
          ) : (
            <p className="max-w-[40rem] rounded-label border border-ligne-forte bg-papier px-4 py-3">
              Les commandes de cette semaine sont fermées. Remise le {longDay(menu.delivery_date)},{" "}
              {menu.delivery_window}. Le prochain menu arrive bientôt.
            </p>
          )}
          {menu.notes && <p className="text-encre-douce">{menu.notes}</p>}
          {!readOnly && (
            <div className="flex flex-wrap items-center gap-3">
              <Button onClick={composeWeek} disabled={week.suggested_basket.length === 0}>
                <Sparkles aria-hidden />
                Composer ma semaine
              </Button>
              {portions > 0 && (
                <Button variant="ghost" onClick={() => setCart({})}>
                  Vider le cabas
                </Button>
              )}
            </div>
          )}
          <p className="text-sm text-encre-douce">
            Plats cuisinés par {menu.provider_name}, classés selon vos goûts, vos notes et ce que commandent les
            autres étudiants.
          </p>
        </header>

        <section aria-label="Plats de la semaine" className="mt-8 grid gap-4 md:grid-cols-2">
          {compatible.map((item) => (
            <DishLabel
              key={item.menu_item_id}
              item={item}
              quantity={cart[item.menu_item_id] ?? 0}
              onChange={(quantity) => setQuantity(item, quantity)}
              max={Math.min(MAX_PORTIONS - portions + (cart[item.menu_item_id] ?? 0), item.remaining ?? MAX_PORTIONS)}
              readOnly={readOnly}
            />
          ))}
        </section>

        {excluded.length > 0 && (
          <details className="group mt-10">
            <summary className="condensed cursor-pointer text-xl font-bold marker:text-encre-douce">
              Écartés d'après votre profil ({excluded.length})
            </summary>
            <div className="mt-4 grid gap-4 md:grid-cols-2">
              {excluded.map((item) => (
                <DishLabel key={item.menu_item_id} item={item} quantity={0} readOnly />
              ))}
            </div>
          </details>
        )}
      </div>

      <aside className="hidden lg:block" aria-label="Mon cabas">
        <div className="sticky top-24">
          <CabasPanel {...panelProps} />
        </div>
      </aside>

      {/* Phones: a bar above the navigation opens the cabas. */}
      <div className="fixed inset-x-0 bottom-[calc(4.25rem+env(safe-area-inset-bottom))] z-20 px-3 lg:hidden">
        <Dialog open={sheetOpen} onOpenChange={setSheetOpen}>
          <DialogTrigger asChild>
            <button
              type="button"
              className="flex w-full items-center justify-between gap-3 rounded-panel border-2 border-encre bg-curcuma px-4 py-3 text-left shadow-[0_6px_0_#33203A]"
            >
              <span className="flex items-center gap-2">
                <ShoppingBag className="size-5" aria-hidden />
                <span className="condensed text-lg font-bold">
                  {portions} repas sur {week.budget.meals_per_week}
                </span>
              </span>
              <span className="tabular font-bold">{euros(total)}</span>
              <span className="text-sm font-semibold underline underline-offset-4">
                {order && !dirty ? "Ma commande" : "Voir le cabas"}
              </span>
            </button>
          </DialogTrigger>
          <DialogContent title="Mon cabas" variant="sheet">
            <CabasPanel {...panelProps} bare />
          </DialogContent>
        </Dialog>
      </div>
    </div>
  );
}

function CabasPanel({
  week,
  profile,
  lines,
  portions,
  fee,
  total,
  delivery,
  onDeliveryChange,
  points,
  dirty,
  submitting,
  onSubmit,
  onCancel,
  cancelling,
  bare = false,
}: {
  week: Week;
  profile: Profile;
  lines: { item: WeekItem; quantity: number }[];
  portions: number;
  fee: number;
  total: number;
  delivery: Delivery;
  onDeliveryChange: (delivery: Delivery) => void;
  points: CollectionPoint[];
  dirty: boolean;
  submitting: boolean;
  onSubmit: () => void;
  onCancel: () => void;
  cancelling: boolean;
  /** Inside the phone sheet: no frame and no title (the sheet has them). */
  bare?: boolean;
}) {
  const menu = week.menu!;
  const order = week.my_order;
  const open = menu.is_open;
  const homeAddress = [profile.address_line, `${profile.postal_code} ${profile.city}`.trim()].filter(Boolean).join(", ");
  const canSubmit = open && portions > 0 && (delivery.mode === "home" ? Boolean(homeAddress) : delivery.pointId !== null);

  return (
    <div className={cn("flex flex-col gap-5", !bare && "rounded-panel border border-ligne-forte bg-papier p-5")}>
      {(!bare || order) && (
        <div className="flex items-baseline justify-between gap-3">
          {!bare && <h2 className="condensed text-2xl font-bold">Mon cabas</h2>}
          {order && <span className="text-sm text-encre-douce">Commande n°{order.id}</span>}
        </div>
      )}

      {order && (
        <p className={cn("rounded-label px-3 py-2 text-sm", dirty ? "bg-curcuma-clair" : "bg-basilic-clair text-basilic-fonce")}>
          {dirty
            ? "Vous avez modifié votre commande : enregistrez pour la mettre à jour."
            : open
              ? `Commande enregistrée. Modifiable jusqu'au ${deadline(menu.order_deadline)}.`
              : `${order.tracking.label}.`}
        </p>
      )}

      <CabasMeter
        planned={week.budget.meals_per_week}
        portions={portions}
        total={total}
        budget={toNumber(week.budget.weekly_budget)}
      />

      {lines.length > 0 ? (
        <ul className="flex flex-col gap-1.5 border-t border-dashed border-ligne-forte pt-4 text-sm">
          {lines.map(({ item, quantity }) => (
            <li key={item.menu_item_id} className="flex justify-between gap-3">
              <span>
                <span className="tabular font-bold">{quantity} ×</span> {item.dish.name}
              </span>
              <span className="tabular shrink-0">{euros(quantity * toNumber(item.unit_price))}</span>
            </li>
          ))}
          {fee > 0 && (
            <li className="flex justify-between gap-3 text-encre-douce">
              <span>Livraison à domicile</span>
              <span className="tabular">{euros(fee)}</span>
            </li>
          )}
        </ul>
      ) : (
        <p className="text-sm text-encre-douce">
          Ajoutez des plats, ou laissez « Composer ma semaine » remplir le cabas selon vos goûts et votre budget.
        </p>
      )}

      <fieldset className="flex flex-col gap-2 border-t border-dashed border-ligne-forte pt-4" disabled={!open}>
        <legend className="mb-2 text-sm font-semibold">Remise</legend>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="radio"
            name="mode"
            className="size-4 accent-[#1E6B47]"
            checked={delivery.mode === "pickup"}
            onChange={() => onDeliveryChange({ ...delivery, mode: "pickup" })}
          />
          Point de collecte (gratuit)
        </label>
        {delivery.mode === "pickup" && (
          <Select
            aria-label="Point de collecte"
            value={delivery.pointId ?? ""}
            onChange={(event) => onDeliveryChange({ ...delivery, pointId: Number(event.target.value) || null })}
          >
            <option value="">Choisir un point</option>
            {points.map((point) => (
              <option key={point.id} value={point.id}>
                {point.name}
              </option>
            ))}
          </Select>
        )}
        {menu.home_delivery_enabled && (
          <label className="flex items-center gap-2 text-sm">
            <input
              type="radio"
              name="mode"
              className="size-4 accent-[#1E6B47]"
              checked={delivery.mode === "home"}
              onChange={() => onDeliveryChange({ ...delivery, mode: "home" })}
            />
            À domicile (+{euros(menu.home_delivery_fee)})
          </label>
        )}
        {delivery.mode === "home" && (
          <p className="text-sm text-encre-douce">
            {homeAddress || "Aucune adresse dans votre profil."}{" "}
            <Link to="/profil" className="text-basilic underline underline-offset-4">
              {homeAddress ? "Modifier" : "Ajouter une adresse"}
            </Link>
          </p>
        )}
      </fieldset>

      {open && (
        <div className="flex flex-col gap-2">
          <Button size="lg" onClick={onSubmit} loading={submitting} disabled={!canSubmit || (order !== null && !dirty)}>
            {order ? "Enregistrer les modifications" : `Valider ma commande, ${euros(total)}`}
          </Button>
          <p className="text-xs text-encre-douce">
            Paiement à la remise des plats. Le paiement par carte en ligne arrive dans une prochaine version.
          </p>
          {order && (
            <Button variant="link" size="sm" className="self-start" onClick={onCancel} loading={cancelling}>
              Annuler ma commande
            </Button>
          )}
        </div>
      )}
    </div>
  );
}
