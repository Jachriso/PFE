import * as React from "react";

import { cn } from "@/lib/utils";

const control =
  "w-full rounded-control border border-ligne-forte bg-papier px-3 text-encre placeholder:text-encre-douce/70 focus-visible:border-basilic focus-visible:outline-none focus-visible:ring-3 focus-visible:ring-curcuma/60 disabled:opacity-60 aria-invalid:border-piment";

export function Input({ className, ...props }: React.ComponentProps<"input">) {
  return <input className={cn(control, "h-11", className)} {...props} />;
}

export function Textarea({ className, ...props }: React.ComponentProps<"textarea">) {
  return <textarea className={cn(control, "min-h-24 py-2.5", className)} {...props} />;
}

export function Select({ className, ...props }: React.ComponentProps<"select">) {
  return <select className={cn(control, "h-11 pr-8", className)} {...props} />;
}

type FieldProps = {
  label: string;
  htmlFor?: string;
  hint?: React.ReactNode;
  error?: string;
  className?: string;
  children: React.ReactNode;
};

/** Label + control + hint + error message, with the error tied to the control for screen readers. */
export function Field({ label, htmlFor, hint, error, className, children }: FieldProps) {
  const describedBy = htmlFor ? `${htmlFor}-message` : undefined;
  return (
    <div className={cn("flex flex-col gap-1.5", className)}>
      <label htmlFor={htmlFor} className="text-sm font-semibold">
        {label}
      </label>
      {React.isValidElement(children) && htmlFor
        ? React.cloneElement(children as React.ReactElement<Record<string, unknown>>, {
            "aria-invalid": error ? true : undefined,
            "aria-describedby": error || hint ? describedBy : undefined,
          })
        : children}
      {(error || hint) && (
        <p
          id={describedBy}
          data-field-error={error ? true : undefined}
          className={cn("text-sm", error ? "text-piment" : "text-encre-douce")}
        >
          {error || hint}
        </p>
      )}
    </div>
  );
}

/** A group of choices (radios or checkboxes) with a visible legend. */
export function ChoiceGroup({
  legend,
  hint,
  error,
  children,
  className,
}: {
  legend: string;
  hint?: string;
  error?: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <fieldset className={cn("flex flex-col gap-2", className)}>
      <legend className="mb-2 text-sm font-semibold">{legend}</legend>
      {hint && <p className="-mt-1 mb-1 text-sm text-encre-douce">{hint}</p>}
      {children}
      {error && (
        <p data-field-error className="text-sm text-piment">
          {error}
        </p>
      )}
    </fieldset>
  );
}

/** A checkbox or radio drawn as a chip; the native input stays for keyboard and screen readers. */
export function Chip({
  type = "checkbox",
  checked,
  onChange,
  name,
  value,
  children,
}: {
  type?: "checkbox" | "radio";
  checked: boolean;
  onChange: (checked: boolean) => void;
  name?: string;
  value?: string;
  children: React.ReactNode;
}) {
  return (
    <label
      className={cn(
        "inline-flex cursor-pointer items-center gap-2 rounded-full border px-3.5 py-2 text-sm font-medium transition-colors has-[:focus-visible]:ring-3 has-[:focus-visible]:ring-curcuma/60",
        checked ? "border-basilic bg-basilic text-white" : "border-ligne-forte bg-papier hover:border-basilic",
      )}
    >
      <input
        type={type}
        className="sr-only"
        checked={checked}
        name={name}
        value={value}
        onChange={(event) => onChange(event.target.checked)}
      />
      {children}
    </label>
  );
}

export function FormError({ message }: { message?: string }) {
  if (!message) return null;
  return (
    <p role="alert" className="rounded-control border border-piment/30 bg-piment-clair px-3 py-2 text-sm text-piment">
      {message}
    </p>
  );
}
