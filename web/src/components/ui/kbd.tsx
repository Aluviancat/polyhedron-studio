import * as React from "react"

import { cn } from "@/lib/utils"

/**
 * Kbd — 键盘按键显示
 * registry:ui item, 消费方通过 shadcn add @ds/kbd 拉走
 *
 * 契约（design F3 §2.1.2）：
 * - 2 export: Kbd / KbdGroup
 * - font-mono 走 --font-mono token
 */
export const Kbd = React.forwardRef<
  HTMLSpanElement,
  React.HTMLAttributes<HTMLSpanElement>
>(({ className, ...props }, ref) => (
  <kbd
    ref={ref}
    data-slot="kbd"
    className={cn(
      "pointer-events-none inline-flex h-7 min-w-7 select-none items-center justify-center gap-1 rounded-md border border-foreground/30 bg-foreground/[0.045] px-2 font-mono text-xs font-semibold text-foreground shadow-vintage-highlight",
      className
    )}
    {...props}
  />
))
Kbd.displayName = "Kbd"

export const KbdGroup = React.forwardRef<
  HTMLDivElement,
  React.HTMLAttributes<HTMLDivElement>
>(({ className, ...props }, ref) => (
  <div
    ref={ref}
    data-slot="kbd-group"
    className={cn("inline-flex items-center gap-1.5", className)}
    {...props}
  />
))
KbdGroup.displayName = "KbdGroup"
