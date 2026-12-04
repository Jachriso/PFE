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
import { deadline, euros, longDay, plural, shortDay, timeLeft, toNumber } from "@/lib/format";
import { cn } from "@/lib/utils";

/** A student orders whole dishes of 5 portions, 2 at most a week. */
const MAX_DISHES = 2;
const PORTIONS_PER_DISH = 5;
/** One dish in the cabas and the slot at which it is picked up (1 or 2). */
type Pick = { itemId: number; slot: number };
type Cart = Pick[];
type Delivery = { mode: "pickup" | "home"; pointId: number | null };
type Line = { item: WeekItem; quantity: number; slot: number };

const draftKey = (menuId: number) => `cabas.draft.${menuId}`;

function cartFromLines(lines: { menu_item_id: number; quantity: number; slot?: number }[]): Cart {
  return lines.flatMap((line) =>
    Array.from({ length: line.quantity }, () => ({ itemId: line.menu_item_id, slot: line.slot ?? 1 })),
  );
}

function cartKey(cart: Cart) {
  return cart
    .map((pick) => `${pick.itemId}:${pick.slot}`)
    .sort()
    .join(",");
}

function sameCart(a: Cart, b: Cart) {
  return cartKey(a) === cartKey(b);
}

/** Groups the picks into order lines: one line per dish and slot. */
function linesOf(cart: Cart, byId: Map<number, WeekItem>): Line[] {
  const lines = new Map<string, Line>();
  for (const pick of cart) {
    const item = byId.get(pick.itemId);
    if (!item) continue;
    const key = `${pick.itemId}:${pick.slot}`;
    const line = lines.get(key);
    if (line) line.quantity += 1;
    else lines.set(key, { item, quantity: 1, slot: pick.slot });
  }
  return [...lines.values()].sort((a, b) => a.slot - b.slot);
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

  const slots = menu.slots;
  const savedCart = useMemo(() => cartFromLines(week.my_order?.lines ?? []), [week]);
  const [cart, setCart] = useState<Cart>(() => {
    if (readOnly) return savedCart;
    try {
      const draft = sessionStorage.getItem(draftKey(menu.id));
      const parsed = draft ? (JSON.parse(draft) as unknown) : null;
      if (Array.isArray(parsed)) return parsed as Cart;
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

  const lines = linesOf(cart, byId);
  const dishes = cart.length;
  const portions = dishes * PORTIONS_PER_DISH;
  const fee = delivery.mode === "home" && menu.home_delivery_enabled ? toNumber(menu.home_delivery_fee) : 0;
  const total = lines.reduce((sum, line) => sum + line.quantity * toNumber(line.item.unit_price), 0) + fee;
  const dirty = !sameCart(cart, savedCart) || (order !== null && (order.delivery_mode !== delivery.mode ||
    (delivery.mode === "pickup" && order.collection_point?.id !== delivery.pointId)));
  const countOf = (itemId: number) => cart.filter((pick) => pick.itemId === itemId).length;

  function setQuantity(item: WeekItem, quantity: number) {
    setCart((current) => {
      const mine = current.filter((pick) => pick.itemId === item.menu_item_id);
      const others = current.length - mine.length;
      const wanted = Math.max(0, Math.min(quantity, MAX_DISHES - others, item.remaining ?? MAX_DISHES));
      if (wanted < mine.length) {
        // Remove the last picks of this dish.
        let toRemove = mine.length - wanted;
        return [...current].reverse().filter((pick) => !(pick.itemId === item.menu_item_id && toRemove-- > 0)).reverse();
      }
      const added: Cart = [];
      for (let n = mine.length; n < wanted; n++) {
        // A dish keeps 3 days: the 2nd dish goes to the 2nd slot when there is one.
        const used = new Set([...current, ...added].map((pick) => pick.slot));
        const free = slots.find((slot) => !used.has(slot.number))?.number ?? 1;
        added.push({ itemId: item.menu_item_id, slot: free });
      }
      return [...current, ...added];
    });
  }

  function setSlot(index: number, slot: number) {
    setCart((current) => current.map((pick, i) => (i === index ? { ...pick, slot } : pick)));
  }

  function composeWeek() {
    setCart(cartFromLines(week.suggested_basket));
    const count = week.suggested_basket.reduce((sum, line) => sum + line.quantity, 0);
    const cost = week.suggested_basket.reduce(
      (sum, line) => sum + line.quantity * toNumber(byId.get(line.menu_item_id)?.unit_price),
      0,
    );
    toast.success(
      `Semaine composée : ${count} plat${count > 1 ? "s" : ""} (${count * PORTIONS_PER_DISH} repas) pour ${euros(cost)}. Ajustez à votre goût.`,
    );
  }

  function submit() {
    placeOrder.mutate(
      {
        menu_id: menu.id,
        lines: lines.map((line) => ({ menu_item_id: line.item.menu_item_id, quantity: line.quantity, slot: line.slot })),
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
        setCart([]);
        toast.success("Commande annulée.");
      },
      onError: (error) => toast.error(error instanceof ApiError ? error.message : "L'annulation n'a pas abouti."),
    });
  }

  const panelProps = {
    week,
    profile,
    cart,
    byId,
    onSlotChange: setSlot,
    dishes,
    portions,
    fee,
    total,
    delivery,
    onDeliveryChange: setDelivery,
    // Only the points relais where the caterer delivers this week.
    points: (options.data?.collection_points ?? []).filter(
      (point) => menu.collection_point_ids.length === 0 || menu.collection_point_ids.includes(point.id),
    ),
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
          {menu.status === "cancelled" ? (
            <p className="max-w-[40rem] rounded-label border border-piment bg-papier px-4 py-3">
              Menu annulé : moins de {menu.min_dishes ?? 4} plats ont été commandés cette semaine, le traiteur ne cuisine
              pas. Aucune commande n'est due. Le prochain menu arrive bientôt.
            </p>
          ) : menu.is_open ? (
            <p className="max-w-[40rem] text-lg">
              Commandez avant le <strong>{deadline(menu.order_deadline)}</strong>{" "}
              <span className="text-encre-douce">({timeLeft(menu.order_deadline)})</span>. Retrait{" "}
              {slots.map((slot, index) => (
                <span key={slot.number}>
                  {index > 0 && " ou "}le {longDay(slot.date)}, {slot.window}
                </span>
              ))}
              .
            </p>
          ) : (
            <p className="max-w-[40rem] rounded-label border border-ligne-forte bg-papier px-4 py-3">
              Les commandes de cette semaine sont fermées. Retrait{" "}
              {slots.map((slot, index) => (
                <span key={slot.number}>
                  {index > 0 && " et "}le {longDay(slot.date)}, {slot.window}
                </span>
              ))}
              . Le prochain menu arrive bientôt.
            </p>
          )}
          {menu.status !== "cancelled" && <ThresholdMeter ordered={menu.dishes_ordered} min={menu.min_dishes ?? 4} />}
          {menu.notes && <p className="text-encre-douce">{menu.notes}</p>}
          {!readOnly && (
            <div className="flex flex-wrap items-center gap-3">
              <Button onClick={composeWeek} disabled={week.suggested_basket.length === 0}>
                <Sparkles aria-hidden />
                Composer ma semaine
              </Button>
              {dishes > 0 && (
                <Button variant="ghost" onClick={() => setCart([])}>
                  Vider le cabas
                </Button>
              )}
            </div>
          )}
          <p className="text-sm text-encre-douce">
            {plural(items.length, "plat")} au choix cette semaine, cuisinés par {menu.provider_name} et classés selon
            vos goûts. Chaque plat contient {PORTIONS_PER_DISH} portions : choisissez-en 1 ou 2 ({PORTIONS_PER_DISH} ou{" "}
            {MAX_DISHES * PORTIONS_PER_DISH} repas).
          </p>
        </header>

        <section aria-label="Plats de la semaine" className="mt-8 grid gap-4 md:grid-cols-2">
          {compatible.map((item) => (
            <DishLabel
              key={item.menu_item_id}
              item={item}
              quantity={countOf(item.menu_item_id)}
              onChange={(quantity) => setQuantity(item, quantity)}
              max={Math.min(MAX_DISHES - dishes + countOf(item.menu_item_id), item.remaining ?? MAX_DISHES)}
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
                  {plural(dishes, "plat")} · {portions} repas sur {week.budget.meals_per_week}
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

function ThresholdMeter({ ordered, min }: { ordered: number; min: number }) {
  const reached = ordered >= min;
  return (
    <div className="flex max-w-[40rem] flex-col gap-1.5">
      <div className="flex items-baseline justify-between gap-3 text-sm">
        <span className="font-semibold">
          {reached ? (
            <>
              <span className="tabular">{ordered}</span> plats commandés cette semaine (minimum {min})
            </>
          ) : (
            <>
              <span className="tabular">
                {ordered} / {min}
              </span>{" "}
              plats commandés cette semaine
            </>
          )}
        </span>
        <span className={reached ? "text-basilic-fonce" : "text-encre-douce"}>
          {reached ? "Le traiteur cuisine" : `Encore ${min - ordered} pour que le traiteur cuisine`}
        </span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-ligne" aria-hidden>
        <div
          className={cn("h-full rounded-full", reached ? "bg-basilic" : "bg-curcuma")}
          style={{ width: `${Math.min(ordered / Math.max(min, 1), 1) * 100}%` }}
        />
      </div>
      {!reached && (
        <p className="text-xs text-encre-douce">
          En dessous de {min} plats à la date limite, le menu est annulé et personne ne paie.
        </p>
      )}
    </div>
  );
}

function CabasPanel({
  week,
  profile,
  cart,
  byId,
  onSlotChange,
  dishes,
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
  cart: Cart;
  byId: Map<number, WeekItem>;
  onSlotChange: (index: number, slot: number) => void;
  dishes: number;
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
  const canSubmit = open && dishes > 0 && (delivery.mode === "home" ? Boolean(homeAddress) : delivery.pointId !== null);
  const slots = menu.slots;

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

      {cart.length > 0 ? (
        <ul className="flex flex-col gap-3 border-t border-dashed border-ligne-forte pt-4 text-sm">
          {cart.map((pick, index) => {
            const item = byId.get(pick.itemId);
            if (!item) return null;
            return (
              <li key={`${pick.itemId}-${index}`} className="flex flex-col gap-1.5">
                <span className="flex justify-between gap-3">
                  <span>
                    <span className="font-bold">1 plat</span> {item.dish.name}{" "}
                    <span className="text-encre-douce">({PORTIONS_PER_DISH} portions)</span>
                  </span>
                  <span className="tabular shrink-0">{euros(item.unit_price)}</span>
                </span>
                {slots.length > 1 ? (
                  <Select
                    aria-label={`Créneau de retrait de ${item.dish.name}`}
                    value={pick.slot}
                    disabled={!open}
                    onChange={(event) => onSlotChange(index, Number(event.target.value))}
                  >
                    {slots.map((slot) => (
                      <option key={slot.number} value={slot.number}>
                        Retrait {shortDay(slot.date)}, {slot.window}
                      </option>
                    ))}
                  </Select>
                ) : (
                  <span className="text-encre-douce">
                    Retrait le {longDay(slots[0].date)}, {slots[0].window}
                  </span>
                )}
              </li>
            );
          })}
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
        <legend className="mb-2 text-sm font-semibold">Point relais</legend>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="radio"
            name="mode"
            className="size-4 accent-[#1E6B47]"
            checked={delivery.mode === "pickup"}
            onChange={() => onDeliveryChange({ ...delivery, mode: "pickup" })}
          />
          Point relais (gratuit)
        </label>
        {delivery.mode === "pickup" && (
          <Select
            aria-label="Point relais"
            value={delivery.pointId ?? ""}
            onChange={(event) => onDeliveryChange({ ...delivery, pointId: Number(event.target.value) || null })}
          >
            <option value="">Choisir un point relais</option>
            {points.map((point) => (
              <option key={point.id} value={point.id}>
                {point.name}
                {point.has_fridge ? "" : " (sans frigo : retrait pendant le créneau)"}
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
