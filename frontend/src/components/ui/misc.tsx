import { AlertCircle, Info } from "lucide-react";

import { cn } from "@/lib/utils";

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("animate-pulse rounded-label bg-ligne/70", className)} aria-hidden />;
}

export function PageLoader() {
  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-4 px-5 py-10" role="status" aria-label="Chargement">
      <Skeleton className="h-12 w-2/3 max-w-md" />
      <Skeleton className="h-5 w-1/2 max-w-sm" />
      <Skeleton className="mt-4 h-40" />
      <Skeleton className="h-40" />
    </div>
  );
}

/** The frame of a page of the app: narrow column, room for the bottom navigation on phones. */
export function Page({ wide = false, className, children }: { wide?: boolean; className?: string; children: React.ReactNode }) {
  return <div className={cn("mx-auto px-5 pt-8 pb-32", wide ? "max-w-5xl" : "max-w-3xl", className)}>{children}</div>;
}

/** Title of a page: large and red (red is readable enough for large titles only). */
export function PageTitle({ children, intro }: { children: React.ReactNode; intro?: React.ReactNode }) {
  return (
    <header>
      <h1 className="display text-[2.5rem] text-balance text-rouge sm:text-[3.25rem]">{children}</h1>
      {intro && <p className="mt-3 text-lg text-encre-douce">{intro}</p>}
    </header>
  );
}

/** A white rounded block. */
export function Card({ className, children, ...props }: React.ComponentProps<"section">) {
  return (
    <section className={cn("rounded-panel border border-ligne bg-papier p-5 sm:p-6", className)} {...props}>
      {children}
    </section>
  );
}

const tones = {
  neutre: "border-ligne-forte bg-papier text-encre",
  bleu: "border-bleu bg-bleu-clair text-bleu-fonce",
  rouge: "border-rouge-fonce/40 bg-rouge-clair text-rouge-fonce",
  plein: "border-encre bg-encre text-fond",
};

export function Badge({
  tone = "neutre",
  className,
  children,
}: {
  tone?: keyof typeof tones;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <span
      className={cn(
        "inline-flex shrink-0 items-center gap-1 rounded-full border px-3 py-1 text-xs font-semibold whitespace-nowrap",
        tones[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}

/** A short message with its icon: information (blue) or problem (red). */
export function Notice({
  tone = "bleu",
  title,
  className,
  children,
}: {
  tone?: "bleu" | "rouge";
  title?: string;
  className?: string;
  children?: React.ReactNode;
}) {
  const Icon = tone === "rouge" ? AlertCircle : Info;
  return (
    <div
      role={tone === "rouge" ? "alert" : "note"}
      className={cn(
        "flex items-start gap-3 rounded-label px-4 py-3 text-[0.9375rem]",
        tone === "rouge" ? "bg-rouge-clair text-encre" : "bg-bleu-clair text-encre",
        className,
      )}
    >
      <Icon className={cn("mt-0.5 size-5 shrink-0", tone === "rouge" ? "text-rouge-fonce" : "text-bleu-fonce")} aria-hidden />
      <div>
        {title && <p className="font-semibold">{title}</p>}
        {children}
      </div>
    </div>
  );
}

/** A key figure: the number, then what it counts. */
export function Stat({ value, label }: { value: React.ReactNode; label: string }) {
  return (
    <div className="rounded-label bg-papier p-4 ring-1 ring-ligne">
      <p className="display tabular text-3xl">{value}</p>
      <p className="mt-1 text-sm text-encre-douce">{label}</p>
    </div>
  );
}

export function EmptyState({ title, children }: { title: string; children?: React.ReactNode }) {
  return (
    <div className="rounded-panel border border-ligne bg-papier px-6 py-10 text-center">
      <p className="condensed text-xl font-bold">{title}</p>
      {children && <div className="mx-auto mt-2 max-w-md text-encre-douce">{children}</div>}
    </div>
  );
}
