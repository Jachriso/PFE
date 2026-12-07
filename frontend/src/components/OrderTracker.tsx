import { Check } from "lucide-react";

import { cn } from "@/lib/utils";

/** The 4 steps of an order, in the order of the API (tracking.step: 1 to 4). */
const STEPS = [
  { label: "Commandé", hint: "Commande payée" },
  { label: "Confirmé", hint: "Seuil atteint, le traiteur cuisine" },
  { label: "Prêt", hint: "À retirer au point relais" },
  { label: "Retiré", hint: "Bon appétit" },
];

/**
 * Where an order (or one dish) stands: commandé → confirmé → prêt → retiré.
 * A finished step shows a tick, the current one is filled and in bold: the colour is never
 * the only sign. A cancelled order (step 0) is shown by the caller, with its reason.
 */
export function OrderTracker({ step, className }: { step: number; className?: string }) {
  const finished = step >= STEPS.length;
  return (
    <ol className={cn("grid grid-cols-4", className)} aria-label="Suivi de la commande">
      {STEPS.map(({ label, hint }, index) => {
        const number = index + 1;
        const done = number < step || finished;
        const current = number === step && !finished;
        return (
          <li
            key={label}
            aria-current={current ? "step" : undefined}
            title={hint}
            className="flex flex-col items-center gap-1.5 text-center"
          >
            <span className="flex w-full items-center" aria-hidden>
              <span className={cn("h-1 flex-1", index === 0 ? "invisible" : number <= step ? "bg-encre" : "bg-ligne")} />
              <span
                className={cn(
                  "grid size-9 shrink-0 place-items-center rounded-full border-2 text-sm font-bold",
                  done && "border-encre bg-encre text-fond",
                  current && "border-encre bg-rouge text-encre",
                  !done && !current && "border-ligne-forte bg-papier text-encre-douce",
                )}
              >
                {done ? <Check className="size-4" /> : number}
              </span>
              <span
                className={cn("h-1 flex-1", index === STEPS.length - 1 ? "invisible" : number < step ? "bg-encre" : "bg-ligne")}
              />
            </span>
            <span className={cn("text-xs sm:text-sm", current ? "font-bold" : done ? "font-medium" : "text-encre-douce")}>
              {label}
            </span>
            <span className="sr-only">{done ? "étape terminée" : current ? "étape en cours" : "étape à venir"}</span>
          </li>
        );
      })}
    </ol>
  );
}
