import { Star } from "lucide-react";
import { useId } from "react";

import { cn } from "@/lib/utils";

/** Five stars as a radio group: works with the keyboard (arrows) and screen readers. */
export function StarRating({
  label,
  value,
  onChange,
  disabled,
}: {
  label: string;
  value: number | null;
  onChange: (stars: number) => void;
  disabled?: boolean;
}) {
  const name = useId();
  return (
    <fieldset className="flex items-center gap-0.5" disabled={disabled}>
      <legend className="sr-only">{label}</legend>
      {[1, 2, 3, 4, 5].map((stars) => (
        <label key={stars} className="cursor-pointer rounded-full p-0.5 has-[:focus-visible]:ring-3 has-[:focus-visible]:ring-curcuma/60">
          <input
            type="radio"
            className="sr-only"
            name={name}
            value={stars}
            checked={value === stars}
            onChange={() => onChange(stars)}
          />
          <Star
            className={cn(
              "size-6 transition-colors",
              value !== null && stars <= value ? "fill-curcuma text-curcuma-fonce" : "text-ligne-forte",
            )}
            aria-hidden
          />
          <span className="sr-only">
            {stars} sur 5
          </span>
        </label>
      ))}
    </fieldset>
  );
}
