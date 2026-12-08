import { AlertTriangle, Minus, Plus, Sparkles, Star } from "lucide-react";

import type { WeekItem } from "@/api/queries";
import { Badge } from "@/components/ui/misc";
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
 * A recipe of the week: name, price of the dish and of one meal, allergens (always visible,
 * with an icon and their names: legal information), and the button to add it to the cabas.
 * The rest (nutrition, composition, where the price comes from) is folded under "Détails".
 */
export function DishLabel({ item, quantity, onChange, max = 3, readOnly }: DishLabelProps) {
  const { dish } = item;
  const soldOut = item.remaining !== null && item.remaining <= 0;
  const disabled = readOnly || !item.compatible || soldOut;
  const titleId = `dish-${item.menu_item_id}`;
  const breakdown = dish.price_breakdown;

  return (
    <article
      aria-labelledby={titleId}
      className={cn(
        "flex flex-col overflow-hidden rounded-panel border bg-papier",
        quantity > 0 ? "border-encre ring-2 ring-rouge" : "border-ligne",
        !item.compatible && "opacity-80",
      )}
    >
      {dish.image_url ? (
        <img src={dish.image_url} alt="" className="aspect-[3/2] w-full object-cover" loading="lazy" />
      ) : null}

      <div className="flex flex-1 flex-col gap-3 p-5">
        <header>
          <h3 id={titleId} className="condensed text-xl leading-tight font-bold text-balance">
            {dish.name}
          </h3>
          {dish.description && <p className="mt-1 text-sm text-encre-douce">{dish.description}</p>}
        </header>

        <div className="flex flex-wrap items-center gap-1.5">
          {dietBadges(dish).map((badge) => (
            <Badge key={badge}>{badge}</Badge>
          ))}
          {item.avg_rating !== null && (
            <span className="inline-flex items-center gap-1 text-xs text-encre-douce">
              <Star className="size-3.5 fill-rouge text-rouge-fonce" aria-hidden />
              {item.avg_rating.toLocaleString("fr-FR")} ({item.ratings_count} avis)
            </span>
          )}
        </div>

        <p className="flex items-start gap-1.5 text-sm">
          <AlertTriangle className="mt-0.5 size-4 shrink-0 text-rouge-fonce" aria-hidden />
          <span>
            <span className="font-semibold">Allergènes : </span>
            {dish.allergens.length === 0
              ? "aucun des 14 allergènes réglementaires"
              : dish.allergens.map((allergen, index) => (
                  <span key={allergen.id}>
                    {index > 0 && ", "}
                    <strong>{allergen.name.toLowerCase()}</strong>
                  </span>
                ))}
          </span>
        </p>

        {item.warnings.map((text) => (
          <p key={text} className="flex items-start gap-1.5 text-sm font-semibold text-rouge-fonce">
            <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden />
            {text}
          </p>
        ))}
        {item.compatible && item.reasons[0] && (
          <p className="flex items-start gap-1.5 text-sm text-bleu-fonce">
            <Sparkles className="mt-0.5 size-4 shrink-0" aria-hidden />
            {item.reasons[0]}
          </p>
        )}

        <details className="text-sm">
          <summary className="inline-flex min-h-9 cursor-pointer items-center text-encre-douce underline underline-offset-4">
            Détails
          </summary>
          <dl className="mt-2 grid grid-cols-[1fr_auto] gap-x-4 gap-y-1">
            {dish.calories_kcal ? (
              <>
                <dt>Énergie par portion</dt>
                <dd className="tabular text-right">{dish.calories_kcal} kcal</dd>
              </>
            ) : null}
            {dish.proteins_g ? (
              <>
                <dt>Protéines</dt>
                <dd className="tabular text-right">{Number(dish.proteins_g)} g</dd>
              </>
            ) : null}
            <dt>Se conserve au frais</dt>
            <dd className="text-right">{dish.shelf_life_days} jours</dd>
            {dish.reheating && (
              <>
                <dt>Réchauffage</dt>
                <dd className="text-right">{dish.reheating}</dd>
              </>
            )}
            {breakdown && (
              <>
                <dt className="mt-2 font-semibold">Coût réel d'une portion (payé au traiteur)</dt>
                <dd />
                <dt>Ingrédients</dt>
                <dd className="tabular text-right">{euros(breakdown.ingredients)}</dd>
                <dt>Travail du traiteur</dt>
                <dd className="tabular text-right">{euros(breakdown.labour)}</dd>
                <dt>Boîte</dt>
                <dd className="tabular text-right">{euros(breakdown.box)}</dd>
                <dt>Cotisations et frais</dt>
                <dd className="tabular text-right">{euros(breakdown.charges)}</dd>
              </>
            )}
          </dl>
          {dish.ingredients && <p className="mt-2 text-encre-douce">{dish.ingredients}</p>}
        </details>

        <footer className="mt-auto flex items-end justify-between gap-3 border-t border-ligne pt-4">
          <p
            className="leading-tight"
            aria-label={`${euros(item.unit_price)} le plat de 5 portions, soit ${euros(item.price_per_meal)} le repas`}
          >
            <span className="tabular text-2xl font-extrabold">{euros(item.price_per_meal)}</span>
            <span className="text-sm font-semibold"> le repas</span>
            <span className="tabular block text-sm text-encre-douce">{euros(item.unit_price)} le plat de 5 portions</span>
          </p>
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
  if (soldOut && value === 0) return <Badge>Complet</Badge>;
  if (disabled && value === 0) return null;
  if (value === 0) {
    return (
      <button
        type="button"
        onClick={() => onChange(1)}
        disabled={max <= 0}
        className="inline-flex h-11 items-center gap-1.5 rounded-full bg-rouge px-5 text-sm font-semibold text-encre hover:bg-rouge-doux disabled:opacity-40"
      >
        <Plus className="size-4" aria-hidden />
        Ajouter
        <span className="sr-only"> {name}</span>
      </button>
    );
  }
  return (
    <div className="flex items-center gap-1 rounded-full border-2 border-encre bg-papier">
      <button
        type="button"
        onClick={() => onChange(value - 1)}
        className="grid size-11 place-items-center rounded-full hover:bg-bleu-clair"
        aria-label={`Retirer un plat de ${name}`}
      >
        <Minus className="size-4" />
      </button>
      <output className="tabular w-6 text-center font-bold" aria-live="polite">
        {value}
      </output>
      <button
        type="button"
        onClick={() => onChange(value + 1)}
        disabled={value >= max}
        className="grid size-11 place-items-center rounded-full hover:bg-bleu-clair disabled:opacity-40"
        aria-label={`Ajouter un plat de ${name}`}
      >
        <Plus className="size-4" />
      </button>
    </div>
  );
}
