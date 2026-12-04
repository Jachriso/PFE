import { AlertCircle } from "lucide-react";
import * as React from "react";

import { cn } from "@/lib/utils";

const control =
  "w-full rounded-control border border-ligne-forte bg-papier px-4 text-encre placeholder:text-encre-douce/80 focus-visible:border-bleu-fonce focus-visible:outline-none focus-visible:ring-3 focus-visible:ring-bleu disabled:opacity-60 aria-invalid:border-rouge-fonce";

export function Input({ className, ...props }: React.ComponentProps<"input">) {
  return <input className={cn(control, "h-12", className)} {...props} />;
}

export function Textarea({ className, ...props }: React.ComponentProps<"textarea">) {
  return <textarea className={cn(control, "min-h-24 py-3", className)} {...props} />;
}

export function Select({ className, ...props }: React.ComponentProps<"select">) {
  return <select className={cn(control, "h-12 pr-8", className)} {...props} />;
}

/** An error is never told by the red alone: an icon and a sentence come with it. */
function ErrorText({ id, children }: { id?: string; children: React.ReactNode }) {
  return (
    <p id={id} data-field-error className="flex items-start gap-1.5 text-sm font-medium text-rouge-fonce">
      <AlertCircle className="mt-0.5 size-4 shrink-0" aria-hidden />
      {children}
    </p>
  );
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
      {error ? (
        <ErrorText id={describedBy}>{error}</ErrorText>
      ) : (
        hint && (
          <p id={describedBy} className="text-sm text-encre-douce">
            {hint}
          </p>
        )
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
      {error && <ErrorText>{error}</ErrorText>}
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
  disabled,
  children,
}: {
  type?: "checkbox" | "radio";
  checked: boolean;
  onChange: (checked: boolean) => void;
  name?: string;
  value?: string;
  disabled?: boolean;
  children: React.ReactNode;
}) {
  return (
    <label
      className={cn(
        "inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-full border px-4 text-sm font-medium transition-colors has-[:focus-visible]:ring-3 has-[:focus-visible]:ring-bleu-fonce",
        // Selected: pastel blue background, dark text and a dark edge (not the colour alone).
        checked ? "border-encre bg-bleu font-semibold text-encre" : "border-ligne-forte bg-papier hover:bg-bleu-clair",
        disabled && "cursor-default opacity-60",
      )}
    >
      <input
        type={type}
        className="sr-only"
        checked={checked}
        name={name}
        value={value}
        disabled={disabled}
        onChange={(event) => onChange(event.target.checked)}
      />
      {children}
    </label>
  );
}

export function FormError({ message }: { message?: string }) {
  if (!message) return null;
  return (
    <p
      role="alert"
      className="flex items-start gap-2 rounded-control border border-rouge-fonce/40 bg-rouge-clair px-4 py-3 text-sm font-medium text-rouge-fonce"
    >
      <AlertCircle className="mt-0.5 size-4 shrink-0" aria-hidden />
      {message}
    </p>
  );
}
