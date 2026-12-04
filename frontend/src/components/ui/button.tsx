import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import { Loader2 } from "lucide-react";
import * as React from "react";

import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-full font-semibold transition-colors disabled:pointer-events-none disabled:opacity-50 [&_svg]:size-[1.1em] [&_svg]:shrink-0",
  {
    variants: {
      variant: {
        // The red of Cabas with DARK text: white on #DA6167 is not readable enough (3.6:1), ink is (4.7:1).
        primary: "bg-rouge text-encre hover:bg-rouge-doux",
        secondary: "border border-ligne-forte bg-papier text-encre hover:bg-bleu-clair",
        ghost: "text-encre hover:bg-bleu-clair",
        danger: "border border-rouge-fonce/50 bg-papier text-rouge-fonce hover:bg-rouge-clair",
        link: "h-auto! rounded-none px-0! text-rouge-fonce underline underline-offset-4 hover:text-encre",
      },
      // 44 px high at least: comfortable under the thumb.
      size: {
        sm: "h-11 px-4 text-sm",
        md: "h-12 px-5 text-[0.9375rem]",
        lg: "h-14 px-7 text-base",
        icon: "size-11",
      },
    },
    defaultVariants: { variant: "primary", size: "md" },
  },
);

type ButtonProps = React.ComponentProps<"button"> &
  VariantProps<typeof buttonVariants> & { asChild?: boolean; loading?: boolean };

export function Button({ className, variant, size, asChild = false, loading, children, disabled, ...props }: ButtonProps) {
  const Comp = asChild ? Slot : "button";
  return (
    <Comp className={cn(buttonVariants({ variant, size }), className)} disabled={disabled || loading} {...props}>
      {asChild ? (
        children
      ) : (
        <>
          {loading && <Loader2 className="animate-spin" aria-hidden />}
          {children}
        </>
      )}
    </Comp>
  );
}
