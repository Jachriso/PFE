import { euros, plural } from "@/lib/format";
import { cn } from "@/lib/utils";

type CabasMeterProps = {
  /** Meals the student plans per week (their profile). */
  planned: number;
  /** Portions currently in the cabas. */
  portions: number;
  total: number;
  budget: number;
  className?: string;
};

/**
 * The signature of Cabas: one box per planned meal, filled as dishes go into the cabas,
 * and the money spent against the weekly budget.
 */
export function CabasMeter({ planned, portions, total, budget, className }: CabasMeterProps) {
  const slots = Math.max(planned, portions);
  const rows = slots <= 14 ? 2 : 3;
  const columns = Math.max(1, Math.ceil(slots / rows));
  const over = total > budget + 0.001;
  const ratio = budget > 0 ? Math.min(total / budget, 1) : 0;
  const left = budget - total;

  return (
    <div className={cn("flex flex-col gap-3", className)}>
      <div
        className="grid gap-1.5"
        style={{ gridTemplateColumns: `repeat(${columns}, minmax(0, 2.5rem))` }}
        role="img"
        aria-label={`${plural(portions, "repas")} dans le cabas sur ${planned} prévus`}
      >
        {Array.from({ length: slots }, (_, index) => {
          const filled = index < portions;
          const extra = index >= planned;
          return (
            <span
              key={`${index}-${filled}`}
              className={cn(
                "aspect-square rounded-[4px] border-2",
                filled ? "animate-pop border-encre bg-curcuma" : "border-dashed border-ligne-forte bg-papier",
                extra && "border-encre-douce bg-curcuma-clair",
              )}
            />
          );
        })}
      </div>
      <div className="flex items-baseline justify-between gap-3">
        <p className="condensed text-lg font-bold">
          {portions} repas <span className="font-medium text-encre-douce">sur {planned}</span>
        </p>
        <p className="tabular text-sm text-encre-douce">
          <span className={cn("text-base font-bold", over ? "text-piment" : "text-encre")}>{euros(total)}</span> sur{" "}
          {euros(budget)}
        </p>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-ligne" aria-hidden>
        <div
          className={cn("h-full rounded-full transition-[width] duration-300", over ? "bg-piment" : "bg-basilic")}
          style={{ width: `${ratio * 100}%` }}
        />
      </div>
      <p className={cn("text-sm", over ? "font-semibold text-piment" : "text-encre-douce")}>
        {over ? `${euros(-left)} au-dessus de votre budget de la semaine` : `Il reste ${euros(left)} dans votre budget`}
      </p>
    </div>
  );
}
