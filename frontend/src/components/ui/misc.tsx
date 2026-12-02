import { cn } from "@/lib/utils";

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("animate-pulse rounded-label bg-ligne/70", className)} aria-hidden />;
}

export function PageLoader() {
  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-4 px-4 py-10" role="status" aria-label="Chargement">
      <Skeleton className="h-12 w-2/3 max-w-md" />
      <Skeleton className="h-5 w-1/2 max-w-sm" />
      <div className="mt-4 grid gap-4 md:grid-cols-2">
        <Skeleton className="h-56" />
        <Skeleton className="h-56" />
      </div>
    </div>
  );
}

const tones = {
  neutre: "border-ligne-forte bg-papier text-encre",
  basilic: "border-basilic/30 bg-basilic-clair text-basilic-fonce",
  curcuma: "border-curcuma/50 bg-curcuma-clair text-encre",
  piment: "border-piment/30 bg-piment-clair text-piment",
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
    <span className={cn("inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-semibold", tones[tone], className)}>
      {children}
    </span>
  );
}

export function EmptyState({ title, children }: { title: string; children?: React.ReactNode }) {
  return (
    <div className="rounded-panel border border-dashed border-ligne-forte bg-papier/60 px-6 py-10 text-center">
      <p className="condensed text-xl font-bold">{title}</p>
      {children && <div className="mx-auto mt-2 max-w-md text-encre-douce">{children}</div>}
    </div>
  );
}
