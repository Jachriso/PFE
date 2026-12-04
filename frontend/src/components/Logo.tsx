import { cn } from "@/lib/utils";

/** The mark: a cabas (market tote) with a meal box peeking out. */
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 40 40" className={cn("size-9", className)} aria-hidden focusable="false">
      <path d="M13 18C13 2.5 27 2.5 27 18" fill="none" stroke="#2A1A1E" strokeWidth="2" strokeLinecap="round" />
      <rect x="10.5" y="13" width="11" height="6.5" rx="1.2" fill="#A8BDEA" stroke="#2A1A1E" strokeWidth="1.2" transform="rotate(-8 16 16)" />
      <rect x="19.5" y="13.8" width="10" height="6" rx="1.2" fill="#FFFFFF" stroke="#2A1A1E" strokeWidth="1.2" transform="rotate(7 25 16)" />
      <path d="M5.5 17.5h29l-2.7 16.3a2.6 2.6 0 0 1-2.57 2.2H10.77a2.6 2.6 0 0 1-2.57-2.2Z" fill="#DA6167" />
      <path d="M9.5 22.5h21" stroke="#FFF9F4" strokeWidth="1.4" strokeDasharray="2.4 2" strokeLinecap="round" opacity=".85" />
    </svg>
  );
}

export function Logo({ className }: { className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-2", className)}>
      <LogoMark />
      <span className="display text-[1.6rem] leading-none">Cabas</span>
    </span>
  );
}
