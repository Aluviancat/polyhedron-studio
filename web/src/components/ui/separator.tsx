import * as React from "react"
import * as SeparatorPrimitive from "@radix-ui/react-separator"

import { cn } from "@/lib/utils"

type SeparatorVariant =
  | "solid"
  | "dotted"
  | "orbital"
  | "strong"
  | "double"
type SeparatorTone = "default" | "muted" | "accent" | "destructive"

const toneClass: Record<SeparatorTone, string> = {
  default: "text-border",
  muted: "text-muted-foreground/75",
  accent: "text-accent",
  destructive: "text-destructive",
}

const horizontalLineClass: Record<SeparatorVariant, string> = {
  solid: "h-[1.5px] bg-current",
  dotted:
    "h-[3px] bg-repeat-x [background-image:radial-gradient(circle,currentColor_0_1.55px,transparent_1.8px)] [background-position:center] [background-size:9px_3px]",
  orbital:
    "h-[2px] [background-image:repeating-linear-gradient(90deg,currentColor_0_7px,transparent_7px_11px,currentColor_11px_13px,transparent_13px_20px)]",
  strong: "h-1 rounded-full bg-current",
  double: "h-[8px] border-y-2 border-current",
}

const verticalLineClass: Record<SeparatorVariant, string> = {
  solid: "w-[1.5px] bg-current",
  dotted:
    "w-[3px] bg-repeat-y [background-image:radial-gradient(circle,currentColor_0_1.55px,transparent_1.8px)] [background-position:center] [background-size:3px_9px]",
  orbital:
    "w-[2px] [background-image:repeating-linear-gradient(180deg,currentColor_0_7px,transparent_7px_11px,currentColor_11px_13px,transparent_13px_20px)]",
  strong: "w-1 rounded-full bg-current",
  double: "w-[8px] border-x-2 border-current",
}

export interface SeparatorProps
  extends React.ComponentPropsWithoutRef<typeof SeparatorPrimitive.Root> {
  variant?: SeparatorVariant
  tone?: SeparatorTone
  decoration?: React.ReactNode
}

/**
 * Separator — Radix semantics plus reusable line structure.
 * Assets remain consumer-owned and enter through the generic decoration slot.
 */
export const Separator = React.forwardRef<
  React.ElementRef<typeof SeparatorPrimitive.Root>,
  SeparatorProps
>(
  (
    {
      className,
      orientation = "horizontal",
      decorative = true,
      variant = "solid",
      tone = "default",
      decoration,
      ...props
    },
    ref,
  ) => {
    const lineClass =
      orientation === "horizontal"
        ? horizontalLineClass[variant]
        : verticalLineClass[variant]

    return (
      <SeparatorPrimitive.Root
        ref={ref}
        decorative={decorative}
        orientation={orientation}
        data-slot="separator"
        data-orientation={orientation}
        data-variant={variant}
        data-tone={tone}
        className={cn(
          "group/separator flex shrink-0 items-center justify-center overflow-visible",
          toneClass[tone],
          orientation === "horizontal"
            ? "h-auto w-full flex-row gap-0"
            : "h-full min-h-6 w-auto self-stretch flex-col gap-0",
          className,
        )}
        {...props}
      >
        <span
          aria-hidden="true"
          data-slot="separator-line"
          className={cn(
            "block shrink-0 grow basis-0",
            orientation === "vertical" && "min-h-2",
            lineClass,
          )}
        />
        {decoration ? (
          <>
            <span
              aria-hidden="true"
              data-slot="separator-decoration"
              className="pointer-events-none relative z-[1] flex shrink-0 items-center justify-center leading-none [&_svg]:shrink-0"
            >
              {decoration}
            </span>
            <span
              aria-hidden="true"
              data-slot="separator-line"
              className={cn(
                "block shrink-0 grow basis-0",
                orientation === "vertical" && "min-h-2",
                lineClass,
              )}
            />
          </>
        ) : null}
      </SeparatorPrimitive.Root>
    )
  },
)
Separator.displayName = SeparatorPrimitive.Root.displayName

export type { SeparatorTone, SeparatorVariant }
