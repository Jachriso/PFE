import { ArrowLeft, ArrowRight, CalendarClock, Refrigerator, Sparkles } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router";

import { ApiError } from "@/api/client";
import {
  useOptions,
  useOrders,
  usePlaceOrder,
  useProfile,
  useWeek,
  type Menu,
  type Order,
  type Profile,
  type Week,
  type WeekItem,
} from "@/api/queries";
import { BudgetMeter, DishCounter } from "@/components/CabasMeter";
import { DishLabel } from "@/components/DishLabel";
import { PaymentForm } from "@/components/PaymentForm";
import { Button } from "@/components/ui/button";
import { Chip, ChoiceGroup } from "@/components/ui/form";
import { Badge, Card, EmptyState, Notice, Page, PageLoader, PageTitle } from "@/components/ui/misc";
import { compactDay, deadline, euros, longDay, plural, shortDay, timeLeft, toNumber } from "@/lib/format";
import { cn } from "@/lib/utils";

/** A student orders whole dishes of 5 portions, 2 at most a week. */
const MAX_DISHES = 3;
const PORTIONS_PER_DISH = 5;
/** A dish keeps 3 days in the fridge: reminded when the pickup day is chosen. */
const FRIDGE_DAYS = 3;

/** One dish in the cabas and the day it is picked up (1, 2 or 3: see menu.slots). */
type Pick = { itemId: number; slot: number };
type Cart = Pick[];
type Delivery = { mode: "pickup" | "home"; pointId: number | null };
type Line = { item: WeekItem; quantity: number; slot: number };
/** The three screens of an order, one main action each. */
type Step = "choose" | "pickup" | "pay";
const STEP_LABELS: { id: Step; label: string }[] = [
  { id: "choose", label: "Plats" },
  { id: "pickup", label: "Retrait" },
  { id: "pay", label: "Paiement" },
];

const draftKey = (menuId: number) => `cabas.draft.${menuId}`;

function cartFromLines(lines: { menu_item_id: number; quantity: number; slot?: number }[]): Cart {
  return lines.flatMap((line) =>
    Array.from({ length: line.quantity }, () => ({ itemId: line.menu_item_id, slot: line.slot ?? 1 })),
  );
}

/** Groups the picks into order lines: one line per dish and pickup day. */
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
      <Page>
        <EmptyState title="Le menu ne s'est pas chargé">Rechargez la page.</EmptyState>
      </Page>
    );
  }
  const { menu, my_order: order } = week.data;
  if (!menu) {
    return (
      <Page>
        <PageTitle>Ma semaine</PageTitle>
        <ActiveOrders />
        <div className="mt-8">
          <EmptyState title="Pas de menu pour l'instant">Le prochain arrive bientôt.</EmptyState>
        </div>
      </Page>
    );
  }
  if (menu.status === "cancelled" || !menu.is_open || order) {
    return <ClosedWeek menu={menu} order={order} />;
  }
  return <OrderFlow key={menu.id} week={week.data} menu={menu} profile={profile.data} />;
}

/** Deadline and pickup days: the two dates the student needs. */
function MenuDates({ menu }: { menu: Menu }) {
  const [first, ...others] = menu.slots;
  return (
    <dl className="grid gap-3 sm:grid-cols-2">
      <div className="rounded-label bg-papier p-4 ring-1 ring-ligne">
        <dt className="text-sm text-encre-douce">Commandez avant le</dt>
        <dd className="mt-0.5 font-bold">{deadline(menu.order_deadline)}</dd>
        <dd className="text-sm text-encre-douce">{timeLeft(menu.order_deadline)}</dd>
      </div>
      <div className="rounded-label bg-papier p-4 ring-1 ring-ligne">
        <dt className="text-sm text-encre-douce">Premier retrait le</dt>
        <dd className="mt-0.5 font-bold">{longDay(first.date)}</dd>
        {others.length > 0 && (
          <dd className="text-sm text-encre-douce">puis {others.map((slot) => compactDay(slot.date)).join(", ")}</dd>
        )}
      </div>
    </dl>
  );
}

/** Orders being prepared (confirmed, ready): a reminder with a link to follow them. */
function ActiveOrders({ exceptMenuId }: { exceptMenuId?: number }) {
  const orders = useOrders();
  const active = (orders.data ?? []).filter(
    (order) => order.status === "confirmed" && order.tracking.step < 4 && order.menu.id !== exceptMenuId,
  );
  if (active.length === 0) return null;
  return (
    <ul className="mt-6 flex flex-col gap-2" aria-label="Commandes en cours">
      {active.map((order) => (
        <li key={order.id}>
          <Link
            to={`/commandes/${order.id}`}
            className="flex min-h-14 items-center justify-between gap-3 rounded-label bg-bleu-clair px-4 py-3 hover:bg-bleu"
          >
            <span>
              <span className="font-semibold">Commande en cours</span>
              <span className="block text-sm text-encre-douce">
                Semaine du {shortDay(order.menu.week_start)} · {order.tracking.label}
              </span>
            </span>
            <span className="inline-flex items-center gap-1 text-sm font-semibold">
              Suivre
              <ArrowRight className="size-4" aria-hidden />
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

/** Nothing to order: the student already ordered, the orders are closed, or the menu is cancelled. */
function ClosedWeek({ menu, order }: { menu: Menu; order: Order | null }) {
  return (
    <Page>
      <PageTitle>Ma semaine</PageTitle>
      <ActiveOrders exceptMenuId={order?.menu.id} />
      <div className="mt-8 flex flex-col gap-5">
        {menu.status === "cancelled" ? (
          <Notice tone="rouge" title="Menu annulé">
            Cette semaine est annulée. Les commandes sont remboursées.
          </Notice>
        ) : order ? (
          <Card className="flex flex-col gap-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="condensed text-2xl font-bold">Commande payée</h2>
              <Badge tone="bleu">{order.tracking.label}</Badge>
            </div>
            <ul className="flex flex-col gap-1">
              {order.lines.map((line) => (
                <li key={line.id} className="flex justify-between gap-3">
                  <span>
                    {line.quantity} × {line.dish_name}
                  </span>
                  <span className="shrink-0 whitespace-nowrap text-encre-douce">{compactDay(line.pickup_date)}</span>
                </li>
              ))}
            </ul>
            <p className="text-sm text-encre-douce">
              Code de retrait : <strong className="tabular tracking-widest text-encre">{order.pickup_code}</strong>
            </p>
            <Button asChild size="lg">
              <Link to={`/commandes/${order.id}`}>Voir ma commande</Link>
            </Button>
          </Card>
        ) : (
          <>
            <Notice title="Les commandes de cette semaine sont fermées">Le prochain menu arrive bientôt.</Notice>
            <Button asChild variant="secondary" className="self-start">
              <Link to="/commandes">Mes commandes</Link>
            </Button>
          </>
        )}
      </div>
    </Page>
  );
}

/** The bar at the bottom of the screen: what the cabas holds and the one main action. */
function ActionBar({ children }: { children: React.ReactNode }) {
  return (
    <div className="fixed inset-x-0 bottom-[calc(3.5rem+env(safe-area-inset-bottom))] z-20 border-t border-ligne bg-papier md:bottom-0">
      <div className="mx-auto flex max-w-3xl items-center justify-between gap-3 px-5 py-3">{children}</div>
    </div>
  );
}

function Steps({ current }: { current: Step }) {
  const position = STEP_LABELS.findIndex((step) => step.id === current);
  return (
    <ol className="mb-6 flex items-center gap-2 text-sm" aria-label="Étapes de la commande">
      {STEP_LABELS.map((step, index) => (
        <li
          key={step.id}
          aria-current={index === position ? "step" : undefined}
          className={cn(
            "inline-flex items-center gap-2 rounded-full px-3 py-1.5",
            index === position ? "bg-encre font-bold text-fond" : "text-encre-douce",
          )}
        >
          <span className="tabular">{index + 1}</span>
          {step.label}
        </li>
      ))}
    </ol>
  );
}

function OrderFlow({ week, menu, profile }: { week: Week; menu: Menu; profile: Profile }) {
  const options = useOptions();
  const placeOrder = usePlaceOrder();
  const navigate = useNavigate();
  const slots = menu.slots;
  const items = week.items;
  const byId = useMemo(() => new Map(items.map((item) => [item.menu_item_id, item])), [items]);

  const [step, setStep] = useState<Step>("choose");
  const [cart, setCart] = useState<Cart>(() => {
    try {
      const draft = sessionStorage.getItem(draftKey(menu.id));
      const parsed = draft ? (JSON.parse(draft) as unknown) : null;
      if (Array.isArray(parsed)) return (parsed as Cart).slice(0, MAX_DISHES);
    } catch {
      /* no draft */
    }
    return [];
  });
  const [delivery, setDelivery] = useState<Delivery>(() => ({
    mode: profile.delivery_mode === "home" && menu.home_delivery_enabled ? "home" : "pickup",
    pointId:
      profile.collection_point && (menu.collection_point_ids.length === 0 || menu.collection_point_ids.includes(profile.collection_point))
        ? profile.collection_point
        : null,
  }));

  useEffect(() => {
    if (cart.length === 0) sessionStorage.removeItem(draftKey(menu.id));
    else sessionStorage.setItem(draftKey(menu.id), JSON.stringify(cart));
  }, [cart, menu.id]);

  // Each screen starts at the top of the page.
  // Braces matter: recent browsers make scrollTo return a promise, and an effect may only
  // return a clean-up function (else React stops the page).
  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, [step]);

  const lines = linesOf(cart, byId);
  const dishes = cart.length;
  const fee = delivery.mode === "home" && menu.home_delivery_enabled ? toNumber(menu.home_delivery_fee) : 0;
  const total = lines.reduce((sum, line) => sum + line.quantity * toNumber(line.item.unit_price), 0) + fee;
  const countOf = (itemId: number) => cart.filter((pick) => pick.itemId === itemId).length;
  // Only the points relais where the caterer delivers this week.
  const points = (options.data?.collection_points ?? []).filter(
    (point) => menu.collection_point_ids.length === 0 || menu.collection_point_ids.includes(point.id),
  );
  const homeAddress = [profile.address_line, `${profile.postal_code ?? ""} ${profile.city ?? ""}`.trim()].filter(Boolean).join(", ");
  const placeChosen = delivery.mode === "home" ? Boolean(homeAddress) : delivery.pointId !== null;

  function setQuantity(item: WeekItem, quantity: number) {
    setCart((current) => {
      const mine = current.filter((pick) => pick.itemId === item.menu_item_id);
      const others = current.length - mine.length;
      const wanted = Math.max(0, Math.min(quantity, MAX_DISHES - others, item.remaining ?? MAX_DISHES));
      if (wanted < mine.length) {
        let toRemove = mine.length - wanted;
        return [...current].reverse().filter((pick) => !(pick.itemId === item.menu_item_id && toRemove-- > 0)).reverse();
      }
      const added: Cart = [];
      for (let n = mine.length; n < wanted; n++) {
        // A dish keeps 3 days: the 2nd dish goes to another pickup day when there is one.
        const used = new Set([...current, ...added].map((pick) => pick.slot));
        const free = slots.find((slot) => !used.has(slot.number))?.number ?? slots[0].number;
        added.push({ itemId: item.menu_item_id, slot: free });
      }
      return [...current, ...added];
    });
  }

  function pay() {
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
          navigate(`/commandes/${saved.id}`, { state: { justPaid: true } });
        },
      },
    );
  }

  if (step === "choose") {
    const compatible = items.filter((item) => item.compatible);
    const excluded = items.filter((item) => !item.compatible);
    // 0 = no threshold (default): every week is cooked, Cabas pays the difference to the caterer.
    const threshold = menu.min_dishes ?? 0;
    const reached = menu.dishes_ordered >= threshold;
    const price = items[0]?.unit_price;
    return (
      <Page wide className="pb-44">
        <Steps current="choose" />
        <PageTitle
          intro={`${plural(items.length, "recette")} du traiteur ${menu.provider_name}. Un plat = ${PORTIONS_PER_DISH} repas${
            price ? `, ${euros(price)} quel que soit le plat` : ""
          }.`}
        >
          Ma semaine
        </PageTitle>
        <ActiveOrders />
        <div className="mt-6 flex flex-col gap-4">
          <MenuDates menu={menu} />
          {threshold > 0 && (
            <p className="text-sm text-encre-douce">
              <span className="tabular font-semibold text-encre">{plural(menu.dishes_ordered, "plat")}</span>{" "}
              {menu.dishes_ordered > 1 ? "commandés" : "commandé"} cette semaine.{" "}
              {reached ? "Le traiteur cuisine." : `Le traiteur cuisine à partir de ${threshold} ; sinon vous êtes remboursé.`}
            </p>
          )}
          {menu.notes && <p className="text-encre-douce">{menu.notes}</p>}
          {week.suggested_basket.length > 0 && dishes === 0 && (
            <Button variant="secondary" className="self-start" onClick={() => setCart(cartFromLines(week.suggested_basket).slice(0, MAX_DISHES))}>
              <Sparkles aria-hidden />
              Choisir pour moi
            </Button>
          )}
        </div>

        <section aria-label="Recettes de la semaine" className="mt-8 grid gap-5 md:grid-cols-2">
          {compatible.map((item) => (
            <DishLabel
              key={item.menu_item_id}
              item={item}
              quantity={countOf(item.menu_item_id)}
              onChange={(quantity) => setQuantity(item, quantity)}
              max={Math.min(MAX_DISHES - dishes + countOf(item.menu_item_id), item.remaining ?? MAX_DISHES)}
            />
          ))}
        </section>

        {excluded.length > 0 && (
          <details className="mt-10">
            <summary className="condensed inline-flex min-h-11 cursor-pointer items-center text-lg font-bold">
              Écartés d'après votre profil ({excluded.length})
            </summary>
            <div className="mt-4 grid gap-5 md:grid-cols-2">
              {excluded.map((item) => (
                <DishLabel key={item.menu_item_id} item={item} quantity={0} readOnly />
              ))}
            </div>
          </details>
        )}

        <ActionBar>
          <div className="flex flex-col">
            <DishCounter count={dishes} max={MAX_DISHES} />
            <span className="text-sm text-encre-douce">{MAX_DISHES} plats maximum</span>
          </div>
          <Button size="lg" disabled={dishes === 0} onClick={() => setStep("pickup")}>
            Continuer
            {dishes > 0 && <span className="tabular">· {euros(total)}</span>}
          </Button>
        </ActionBar>
      </Page>
    );
  }

  if (step === "pickup") {
    const sameDay = dishes > 1 && new Set(cart.map((pick) => pick.slot)).size === 1;
    return (
      <Page className="pb-44">
        <Steps current="pickup" />
        <PageTitle intro="Un jour de retrait par plat.">Retrait</PageTitle>

        <div className="mt-6 flex flex-col gap-5">
          {cart.map((pick, index) => {
            const item = byId.get(pick.itemId);
            if (!item) return null;
            return (
              <Card key={`${pick.itemId}-${index}`}>
                <ChoiceGroup legend={`${item.dish.name} · ${PORTIONS_PER_DISH} portions`}>
                  <div className="flex flex-wrap gap-2">
                    {slots.map((slot) => (
                      <Chip
                        key={slot.number}
                        type="radio"
                        name={`slot-${index}`}
                        value={String(slot.number)}
                        checked={pick.slot === slot.number}
                        onChange={() =>
                          setCart((current) => current.map((p, i) => (i === index ? { ...p, slot: slot.number } : p)))
                        }
                      >
                        <span className="inline-block first-letter:uppercase">{compactDay(slot.date)}</span>
                        {slot.window && <span className="font-normal text-encre-douce">{slot.window}</span>}
                      </Chip>
                    ))}
                  </div>
                </ChoiceGroup>
              </Card>
            );
          })}

          <div role="note" className="flex items-start gap-3 rounded-label bg-bleu-clair px-4 py-3">
            <Refrigerator className="mt-0.5 size-5 shrink-0 text-bleu-fonce" aria-hidden />
            <p>
              <strong>Un plat se conserve {FRIDGE_DAYS} jours au réfrigérateur.</strong>
              {sameDay && ` ${dishes * PORTIONS_PER_DISH} repas le même jour, c'est beaucoup : choisissez deux jours si possible.`}
            </p>
          </div>

          <Card>
            <ChoiceGroup legend="Point relais">
              <div className="flex flex-col gap-2">
                {points.map((point) => {
                  const checked = delivery.mode === "pickup" && delivery.pointId === point.id;
                  return (
                    <label
                      key={point.id}
                      className={cn(
                        "flex min-h-14 cursor-pointer flex-col justify-center rounded-label border px-4 py-3 has-[:focus-visible]:ring-3 has-[:focus-visible]:ring-bleu-fonce",
                        checked ? "border-encre bg-bleu" : "border-ligne-forte bg-papier hover:bg-bleu-clair",
                      )}
                    >
                      <input
                        type="radio"
                        name="point"
                        className="sr-only"
                        checked={checked}
                        onChange={() => setDelivery({ mode: "pickup", pointId: point.id })}
                      />
                      <span className="font-semibold">{point.name}</span>
                      <span className={cn("text-sm", checked ? "text-encre" : "text-encre-douce")}>
                        {point.address}, {point.postal_code} {point.city}
                        {point.has_fridge ? "" : " · sans frigo : venez pendant le créneau"}
                      </span>
                    </label>
                  );
                })}
                {menu.home_delivery_enabled && (
                  <label
                    className={cn(
                      "flex min-h-14 cursor-pointer flex-col justify-center rounded-label border px-4 py-3 has-[:focus-visible]:ring-3 has-[:focus-visible]:ring-bleu-fonce",
                      delivery.mode === "home" ? "border-encre bg-bleu" : "border-ligne-forte bg-papier hover:bg-bleu-clair",
                    )}
                  >
                    <input
                      type="radio"
                      name="point"
                      className="sr-only"
                      checked={delivery.mode === "home"}
                      onChange={() => setDelivery({ ...delivery, mode: "home" })}
                    />
                    <span className="font-semibold">À domicile (+{euros(menu.home_delivery_fee)})</span>
                    <span className="text-sm">{homeAddress || "Ajoutez une adresse dans votre profil."}</span>
                  </label>
                )}
              </div>
            </ChoiceGroup>
          </Card>

          <Card className="flex flex-col gap-4">
            <ul className="flex flex-col gap-1.5">
              {lines.map((line) => (
                <li key={`${line.item.menu_item_id}-${line.slot}`} className="flex justify-between gap-3">
                  <span>
                    {line.quantity} × {line.item.dish.name}
                  </span>
                  <span className="tabular">{euros(line.quantity * toNumber(line.item.unit_price))}</span>
                </li>
              ))}
              {fee > 0 && (
                <li className="flex justify-between gap-3 text-encre-douce">
                  <span>Livraison à domicile</span>
                  <span className="tabular">{euros(fee)}</span>
                </li>
              )}
            </ul>
            <p className="flex items-baseline justify-between gap-3 border-t border-ligne pt-3">
              <span className="condensed text-xl font-bold">Total</span>
              <span className="text-right">
                <span className="tabular text-xl font-bold">{euros(total)}</span>
                <span className="tabular block text-sm text-encre-douce">
                  {euros(total / (dishes * PORTIONS_PER_DISH))} le repas
                </span>
              </span>
            </p>
            <BudgetMeter
              spent={toNumber(week.budget.month_spent)}
              order={total}
              budget={toNumber(week.budget.monthly_budget)}
              month={week.budget.month}
            />
          </Card>
        </div>

        <ActionBar>
          <Button variant="ghost" onClick={() => setStep("choose")}>
            <ArrowLeft aria-hidden />
            Plats
          </Button>
          <Button size="lg" disabled={!placeChosen} onClick={() => setStep("pay")}>
            Payer {euros(total)}
          </Button>
        </ActionBar>
      </Page>
    );
  }

  const point = points.find((p) => p.id === delivery.pointId);
  return (
    <Page>
      <Steps current="pay" />
      <PageTitle>Paiement</PageTitle>
      <div className="mt-6 flex flex-col gap-5">
        <Card className="flex flex-col gap-2">
          <p className="flex items-center gap-2 font-semibold">
            <CalendarClock className="size-5 shrink-0" aria-hidden />
            {delivery.mode === "home" ? "Livraison à domicile" : point?.name}
          </p>
          <ul className="flex flex-col gap-1 text-[0.9375rem]">
            {lines.map((line) => {
              const slot = slots.find((s) => s.number === line.slot);
              return (
                <li key={`${line.item.menu_item_id}-${line.slot}`} className="flex justify-between gap-3">
                  <span>
                    {line.quantity} × {line.item.dish.name}
                  </span>
                  <span className="shrink-0 whitespace-nowrap text-encre-douce">{slot ? compactDay(slot.date) : ""}</span>
                </li>
              );
            })}
          </ul>
        </Card>
        <Card>
          <PaymentForm
            amount={total}
            submitting={placeOrder.isPending}
            error={placeOrder.isError ? (placeOrder.error instanceof ApiError ? placeOrder.error.message : "Le paiement n'est pas passé.") : undefined}
            onPay={pay}
          />
        </Card>
        <Button variant="ghost" className="self-start" onClick={() => setStep("pickup")}>
          <ArrowLeft aria-hidden />
          Retrait
        </Button>
      </div>
    </Page>
  );
}
