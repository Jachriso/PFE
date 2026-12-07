import { AlertCircle } from "lucide-react";

import { euros, monthName } from "@/lib/format";
import { cn } from "@/lib/utils";

/**
 * The counter of the cabas: one dot per dish the student may take (2 at most), filled as
 * dishes are added, with the figure next to it ("1 / 2").
 */
export function DishCounter({ count, max, className }: { count: number; max: number; className?: string }) {
  return (
    <div
      className={cn("flex items-center gap-2.5", className)}
      role="status"
      aria-label={`${count} plat${count > 1 ? "s" : ""} dans le cabas, ${max} plats maximum`}
    >
      <span className="flex gap-1.5" aria-hidden>
        {Array.from({ length: max }, (_, index) => (
          <span
            key={`${index}-${index < count}`}
            className={cn(
              "size-5 rounded-full border-2 border-encre",
              index < count ? "animate-pop bg-rouge" : "bg-papier",
            )}
          />
        ))}
      </span>
      <span className="tabular text-lg font-bold" aria-hidden>
        {count} / {max}
      </span>
    </div>
  );
}

/**
 * The money of the month: what is already paid, what this order adds, against the ceiling of
 * the student budget (200 €). Above the ceiling the student is warned, not blocked.
 */
export function BudgetMeter({
  spent,
  order,
  budget,
  month,
  className,
}: {
  /** Already paid for the dishes of this month. */
  spent: number;
  /** Total of the order being placed. */
  order: number;
  budget: number;
  /** First day of the month concerned ("2026-12-01"). */
  month: string;
  className?: string;
}) {
  const total = spent + order;
  const over = total > budget + 0.001;
  const part = (value: number) => `${Math.min(value / Math.max(budget, 1), 1) * 100}%`;

  return (
    <div className={cn("flex flex-col gap-2", className)}>
      <div className="flex items-baseline justify-between gap-3 text-sm">
        <span className="font-semibold">Budget de {monthName(month)}</span>
        <span className="tabular">
          <span className="text-base font-bold">{euros(total)}</span> sur {euros(budget)}
        </span>
      </div>
      <div className="relative h-2.5 overflow-hidden rounded-full bg-ligne" aria-hidden>
        <div className="absolute inset-y-0 left-0 rounded-full bg-rouge" style={{ width: part(total) }} />
        <div className="absolute inset-y-0 left-0 rounded-full bg-encre" style={{ width: part(spent) }} />
      </div>
      {over ? (
        <p className="flex items-start gap-1.5 text-sm font-semibold text-rouge-fonce">
          <AlertCircle className="mt-0.5 size-4 shrink-0" aria-hidden />
          {euros(total - budget)} au-dessus de votre budget du mois.
        </p>
      ) : (
        <p className="text-sm text-encre-douce">
          {spent > 0 ? `Déjà payé ce mois-ci : ${euros(spent)}. ` : ""}Il vous restera {euros(budget - total)}.
        </p>
      )}
    </div>
  );
}
