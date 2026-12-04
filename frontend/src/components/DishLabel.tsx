import { AlertTriangle, Check, Minus, Plus, Star, UtensilsCrossed } from "lucide-react";

import type { WeekItem } from "@/api/queries";
import { euros } from "@/lib/format";
import { cn } from "@/lib/utils";

type DishLabelProps = {
  item: WeekItem;
  quantity: number;
  onChange?: (quantity: number) => void;
  /** Max dishes (of 5 portions) the student can still add: 2 a week, and the capacity of the caterer. */
  max?: number;
  readOnly?: boolean;
};

function dietBadges(dish: WeekItem["dish"]): string[] {
  const badges = [];
  if (dish.is_vegan) badges.push("Vegan");
  else if (dish.is_vegetarian) badges.push("Végétarien");
  if (dish.is_halal) badges.push("Halal");
  if (dish.contains_pork) badges.push("Contient du porc");
  return badges;
}

/**
 * A dish drawn as the label stuck on a meal box: name, price sticker, why it is
 * recommended, nutrition, storage, and the allergens in bold as on a real label.
 */
export function DishLabel({ item, quantity, onChange, max = 2, readOnly }: DishLabelProps) {
  const { dish } = item;
  const soldOut = item.remaining !== null && item.remaining <= 0;
  const disabled = readOnly || !item.compatible || soldOut;
  const titleId = `dish-${item.menu_item_id}`;

  return (
    <article
      aria-labelledby={titleId}
      className={cn(
        "relative flex flex-col overflow-hidden rounded-label border bg-papier",
        quantity > 0 ? "border-encre ring-2 ring-curcuma" : "border-ligne-forte",
        !item.compatible && "opacity-75",
      )}
    >
      {dish.image_url ? (
        <img src={dish.image_url} alt="" className="aspect-[3/2] w-full object-cover" loading="lazy" />
      ) : null}

      <div className="flex flex-1 flex-col gap-3 p-4">
        <header className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <h3 id={titleId} className="display text-[1.6rem] text-balance">
              {dish.name}
            </h3>
            {dish.description && <p className="mt-1 text-sm text-encre-douce">{dish.description}</p>}
          </div>
          <span
            className="tabular condensed grid size-[5.25rem] shrink-0 -rotate-6 place-items-center content-center gap-0.5 rounded-full border-2 border-encre bg-curcuma text-center leading-none"
            aria-label={`Prix : ${euros(item.unit_price)} le plat de 5 portions, soit ${euros(item.price_per_meal)} le repas`}
          >
            <span className="text-[1.05rem] font-extrabold">{euros(item.unit_price)}</span>
            <span className="text-[0.7rem] font-semibold">les 5 portions</span>
            <span className="text-[0.7rem]">{euros(item.price_per_meal)}/repas</span>
          </span>
        </header>

        {(item.reasons.length > 0 || item.warnings.length > 0) && (
          <ul className="flex flex-col gap-1 text-sm">
            {item.warnings.map((text) => (
              <li key={text} className="flex items-start gap-1.5 font-semibold text-piment">
                <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden />
                {text}
              </li>
            ))}
            {item.reasons.map((text) => (
              <li key={text} className="flex items-start gap-1.5 text-basilic-fonce">
                <Check className="mt-0.5 size-4 shrink-0" aria-hidden />
                {text}
              </li>
            ))}
          </ul>
        )}

        <dl className="mt-auto grid grid-cols-3 gap-2 border-t border-dashed border-ligne-forte pt-3 text-sm">
          <div>
            <dt className="text-encre-douce">Énergie</dt>
            <dd className="tabular font-semibold">{dish.calories_kcal ? `${dish.calories_kcal} kcal` : "–"}</dd>
          </div>
          <div>
            <dt className="text-encre-douce">Protéines</dt>
            <dd className="tabular font-semibold">{dish.proteins_g ? `${Number(dish.proteins_g)} g` : "–"}</dd>
          </div>
          <div>
            <dt className="text-encre-douce">Au frais</dt>
            <dd className="font-semibold">{dish.shelf_life_days} jours</dd>
          </div>
        </dl>

        {dish.price_breakdown && (
          <details className="text-sm">
            <summary className="cursor-pointer text-encre-douce">D'où vient le prix ?</summary>
            <dl className="mt-2 grid grid-cols-[1fr_auto] gap-x-4 gap-y-1">
              <dt>Ingrédients (par portion)</dt>
              <dd className="tabular text-right">{euros(dish.price_breakdown.ingredients)}</dd>
              <dt>Travail du traiteur</dt>
              <dd className="tabular text-right">{euros(dish.price_breakdown.labour)}</dd>
              <dt>Boîte</dt>
              <dd className="tabular text-right">{euros(dish.price_breakdown.box)}</dd>
              <dt>Cotisations et frais de paiement</dt>
              <dd className="tabular text-right">{euros(dish.price_breakdown.charges)}</dd>
              <dt className="font-semibold">Plat de 5 portions (calculé)</dt>
              <dd className="tabular text-right font-semibold">{euros(dish.price_breakdown.computed_price)}</dd>
            </dl>
          </details>
        )}

        <p className="text-sm">
          <span className="text-encre-douce">Allergènes : </span>
          {dish.allergens.length === 0
            ? "aucun des 14 allergènes réglementaires"
            : dish.allergens.map((a, i) => (
                <span key={a.id}>
                  {i > 0 && ", "}
                  <strong>{a.name.toLowerCase()}</strong>
                </span>
              ))}
        </p>

        <footer className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-1.5">
            {dietBadges(dish).map((badge) => (
              <span key={badge} className="rounded-full border border-ligne-forte px-2 py-0.5 text-xs font-semibold">
                {badge}
              </span>
            ))}
            {item.avg_rating !== null && (
              <span className="inline-flex items-center gap-1 text-xs text-encre-douce">
                <Star className="size-3.5 fill-curcuma text-curcuma-fonce" aria-hidden />
                {item.avg_rating.toLocaleString("fr-FR")} ({item.ratings_count} avis)
              </span>
            )}
          </div>
          {onChange && !readOnly && (
            <QuantityStepper
              name={dish.name}
              value={quantity}
              onChange={onChange}
              max={max}
              disabled={disabled}
              soldOut={soldOut}
            />
          )}
        </footer>
        {!item.compatible && !readOnly && (
          <p className="flex items-center gap-1.5 text-xs text-encre-douce">
            <UtensilsCrossed className="size-3.5" aria-hidden />
            Écarté d'après votre profil. Modifiez votre régime ou vos allergies dans votre profil si besoin.
          </p>
        )}
      </div>
    </article>
  );
}

function QuantityStepper({
  name,
  value,
  onChange,
  max,
  disabled,
  soldOut,
}: {
  name: string;
  value: number;
  onChange: (value: number) => void;
  max: number;
  disabled?: boolean;
  soldOut?: boolean;
}) {
  if (soldOut && value === 0) {
    return <span className="text-sm font-semibold text-encre-douce">Complet</span>;
  }
  if (disabled && value === 0) return null;
  if (value === 0) {
    return (
      <button
        type="button"
        onClick={() => onChange(1)}
        className="inline-flex h-10 items-center gap-1.5 rounded-control bg-basilic px-4 text-sm font-semibold text-white hover:bg-basilic-fonce"
      >
        <Plus className="size-4" aria-hidden />
        Ajouter
        <span className="sr-only"> {name}</span>
      </button>
    );
  }
  return (
    <div className="flex items-center gap-1 rounded-control border border-encre bg-papier p-0.5">
      <button
        type="button"
        onClick={() => onChange(value - 1)}
        className="grid size-9 place-items-center rounded-[8px] hover:bg-basilic-clair"
        aria-label={`Retirer un plat de ${name}`}
      >
        <Minus className="size-4" />
      </button>
      <output className="tabular w-7 text-center font-bold" aria-live="polite">
        {value}
      </output>
      <button
        type="button"
        onClick={() => onChange(value + 1)}
        disabled={value >= max}
        className="grid size-9 place-items-center rounded-[8px] hover:bg-basilic-clair disabled:opacity-40"
        aria-label={`Ajouter un plat de ${name}`}
      >
        <Plus className="size-4" />
      </button>
    </div>
  );
}
