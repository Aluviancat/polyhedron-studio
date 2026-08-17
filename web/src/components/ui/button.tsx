import * as React from "react"
import { cva, type VariantProps } from "class-variance-authority"
import * as Slot from "@radix-ui/react-slot"

import { cn } from "@/lib/utils"

const buttonVariants = cva(
  "group/button inline-flex shrink-0 items-center justify-center rounded-lg border-2 text-sm font-bold whitespace-nowrap transition-[color,background-color,background-position,border-color,box-shadow,opacity,translate] duration-fast ease-out outline-none select-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 disabled:pointer-events-none disabled:opacity-50 disabled:transition-none motion-reduce:transition-none aria-invalid:border-destructive aria-invalid:ring-3 aria-invalid:ring-destructive/20 dark:aria-invalid:border-destructive/50 dark:aria-invalid:ring-destructive/40 [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-4",
  {
    variants: {
      variant: {
        default:
          "border-shadow-ink bg-primary bg-linear-to-b from-white/20 to-white/0 to-45% bg-[length:100%_180%] bg-top text-primary-foreground hover:bg-bottom active:bg-top active:shadow-[inset_0_2px_0_color-mix(in_oklab,var(--color-shadow-ink)_18%,transparent)] aria-expanded:bg-bottom",
        outline:
          "relative isolate overflow-hidden bg-card text-foreground before:pointer-events-none before:absolute before:inset-0 before:bg-[linear-gradient(90deg,color-mix(in_oklab,var(--color-ring)_46%,transparent)_0%,color-mix(in_oklab,var(--color-ring)_22%,transparent)_8%,color-mix(in_oklab,var(--color-ring)_8%,transparent)_17%,transparent_30%,transparent_70%,color-mix(in_oklab,var(--color-ring)_8%,transparent)_83%,color-mix(in_oklab,var(--color-ring)_22%,transparent)_92%,color-mix(in_oklab,var(--color-ring)_46%,transparent)_100%)] before:opacity-0 before:transition-opacity before:duration-fast before:ease-out before:content-[''] hover:before:opacity-70 active:before:opacity-100 aria-expanded:bg-ring/10 aria-expanded:text-foreground aria-expanded:before:opacity-80 focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:ring-offset-background disabled:border-ring/30 disabled:bg-ring/15 disabled:text-foreground/55 disabled:opacity-100 disabled:before:opacity-0 motion-reduce:before:transition-none dark:bg-input/30",
        secondary:
          "border-shadow-ink bg-secondary bg-linear-to-b from-white/20 to-white/0 to-45% bg-[length:100%_180%] bg-top text-secondary-foreground hover:bg-bottom active:bg-top active:shadow-[inset_0_2px_0_color-mix(in_oklab,var(--color-shadow-ink)_18%,transparent)] aria-expanded:bg-bottom aria-expanded:text-secondary-foreground",
        ghost:
          "relative isolate overflow-hidden border-transparent bg-foreground/5 before:pointer-events-none before:absolute before:inset-x-0 before:bottom-0 before:-z-10 before:h-full before:translate-y-full before:bg-[color-mix(in_oklab,var(--color-accent)_22%,var(--color-muted))] before:opacity-0 before:transition-[translate,opacity] before:duration-slow before:ease-out before:content-[''] before:[clip-path:polygon(0_9%,16%_7%,32%_10%,50%_6%,68%_10%,84%_7%,100%_9%,100%_100%,0_100%)] hover:text-foreground hover:before:translate-y-[38%] hover:before:opacity-80 active:before:translate-y-[22%] active:before:opacity-100 active:before:duration-fast active:[&_svg]:translate-y-px active:[&_svg]:scale-95 aria-expanded:text-foreground aria-expanded:before:translate-y-[38%] aria-expanded:before:opacity-80 focus-visible:ring-2 focus-visible:ring-offset-1 focus-visible:ring-offset-background disabled:before:translate-y-full disabled:before:opacity-0 motion-reduce:before:transition-none dark:before:bg-[color-mix(in_oklab,var(--color-accent)_34%,var(--color-muted))] [&_[data-slot=avatar]]:transition-[box-shadow,filter,scale] [&_[data-slot=avatar]]:duration-normal [&_[data-slot=avatar]]:ease-out hover:[&_[data-slot=avatar]]:scale-105 hover:[&_[data-slot=avatar]]:brightness-105 hover:[&_[data-slot=avatar]]:ring-2 hover:[&_[data-slot=avatar]]:ring-accent active:[&_[data-slot=avatar]]:scale-95 active:[&_[data-slot=avatar]]:brightness-95 active:[&_[data-slot=avatar]]:ring-1 focus-visible:[&_[data-slot=avatar]]:ring-2 focus-visible:[&_[data-slot=avatar]]:ring-ring disabled:hover:[&_[data-slot=avatar]]:scale-100 disabled:hover:[&_[data-slot=avatar]]:brightness-100 motion-reduce:[&_[data-slot=avatar]]:transition-none motion-reduce:hover:[&_[data-slot=avatar]]:scale-100 motion-reduce:active:[&_[data-slot=avatar]]:scale-100",
        destructive:
          "relative overflow-visible border border-destructive bg-destructive/15 text-destructive hover:bg-destructive/20 hover:shadow-[0_0_0_1px_color-mix(in_oklab,var(--color-destructive)_34%,transparent),0_0_12px_color-mix(in_oklab,var(--color-destructive)_28%,transparent)] hover:[&_svg]:drop-shadow-[0_0_5px_color-mix(in_oklab,var(--color-destructive)_60%,transparent)] active:bg-destructive/15 active:shadow-none active:outline-2 active:outline-dotted active:outline-offset-2 active:outline-destructive active:[&_svg]:filter-none aria-expanded:bg-destructive/20 focus-visible:border-destructive focus-visible:ring-0 focus-visible:outline-2 focus-visible:outline-dotted focus-visible:outline-offset-2 focus-visible:outline-destructive disabled:shadow-none disabled:[&_svg]:filter-none dark:bg-destructive/20 dark:hover:bg-destructive/25 dark:active:bg-destructive/20",
        link:
          "relative border-transparent text-ring no-underline after:pointer-events-none after:absolute after:inset-x-2 after:bottom-0.5 after:h-1 after:origin-left after:scale-x-0 after:bg-current after:opacity-0 after:transition-[scale,opacity] after:duration-fast after:ease-out after:content-[''] hover:after:scale-x-100 hover:after:opacity-100 active:opacity-70 active:after:scale-x-75 active:after:opacity-100 aria-expanded:after:scale-x-100 aria-expanded:after:opacity-100 focus-visible:border-transparent focus-visible:ring-0 focus-visible:outline-2 focus-visible:outline-solid focus-visible:outline-offset-4 focus-visible:outline-ring disabled:hover:after:scale-x-0 disabled:hover:after:opacity-0 motion-reduce:after:transition-none",
        // Space travel 专属：flat 万寿菊 + 双层贴纸投影（R2 参照图：无渐变无光晕）
        aurora:
          "bg-accent bg-linear-to-b from-white/25 to-white/0 to-45% text-accent-foreground shadow-sticker-accent hover:not-[[aria-haspopup]]:-translate-y-px hover:bg-accent/90 hover:duration-normal hover:ease-bounce active:not-[[aria-haspopup]]:translate-y-0.5 active:not-[[aria-haspopup]]:bg-accent/80 active:not-[[aria-haspopup]]:shadow-hard-sm active:duration-fast active:ease-out aria-expanded:bg-accent/90 aria-expanded:shadow-sticker-accent aria-expanded:hover:not-[[aria-haspopup]]:translate-y-0 aria-expanded:active:not-[[aria-haspopup]]:translate-y-0 aria-expanded:active:not-[[aria-haspopup]]:shadow-sticker-accent data-[state]:shadow-sticker-accent data-[state]:hover:not-[[aria-haspopup]]:translate-y-0 data-[state]:active:not-[[aria-haspopup]]:translate-y-0 data-[state]:active:not-[[aria-haspopup]]:shadow-sticker-accent focus-visible:ring-offset-2 focus-visible:ring-offset-background motion-reduce:shadow-sticker-accent motion-reduce:hover:not-[[aria-haspopup]]:translate-y-0 motion-reduce:active:not-[[aria-haspopup]]:translate-y-0 motion-reduce:active:not-[[aria-haspopup]]:shadow-sticker-accent",
        // Space travel 专属：flat 番茄红 + 双层贴纸投影
        nebula:
          "bg-nebula bg-linear-to-b from-white/25 to-white/0 to-45% text-nebula-foreground shadow-sticker-nebula hover:not-[[aria-haspopup]]:-translate-y-px hover:bg-nebula/90 hover:duration-normal hover:ease-bounce active:not-[[aria-haspopup]]:translate-y-0.5 active:not-[[aria-haspopup]]:bg-nebula/80 active:not-[[aria-haspopup]]:shadow-hard-sm active:duration-fast active:ease-out aria-expanded:bg-nebula/90 aria-expanded:shadow-sticker-nebula aria-expanded:hover:not-[[aria-haspopup]]:translate-y-0 aria-expanded:active:not-[[aria-haspopup]]:translate-y-0 aria-expanded:active:not-[[aria-haspopup]]:shadow-sticker-nebula data-[state]:shadow-sticker-nebula data-[state]:hover:not-[[aria-haspopup]]:translate-y-0 data-[state]:active:not-[[aria-haspopup]]:translate-y-0 data-[state]:active:not-[[aria-haspopup]]:shadow-sticker-nebula focus-visible:ring-offset-2 focus-visible:ring-offset-background motion-reduce:shadow-sticker-nebula motion-reduce:hover:not-[[aria-haspopup]]:translate-y-0 motion-reduce:active:not-[[aria-haspopup]]:translate-y-0 motion-reduce:active:not-[[aria-haspopup]]:shadow-sticker-nebula",
      },
      size: {
        default:
          "h-8 gap-1.5 px-2.5 has-data-[icon=inline-end]:pr-2 has-data-[icon=inline-start]:pl-2",
        xs: "h-6 gap-1 rounded-[min(var(--radius-md),10px)] px-2 text-xs in-data-[slot=button-group]:rounded-lg has-data-[icon=inline-end]:pr-1.5 has-data-[icon=inline-start]:pl-1.5 [&_svg:not([class*='size-'])]:size-3",
        sm: "h-7 gap-1 rounded-[min(var(--radius-md),12px)] px-2.5 text-[0.8rem] in-data-[slot=button-group]:rounded-lg has-data-[icon=inline-end]:pr-1.5 has-data-[icon=inline-start]:pl-1.5 [&_svg:not([class*='size-'])]:size-3.5",
        lg: "h-9 gap-1.5 px-2.5 has-data-[icon=inline-end]:pr-2 has-data-[icon=inline-start]:pl-2",
        icon: "size-8",
        "icon-xs":
          "size-6 rounded-[min(var(--radius-md),10px)] in-data-[slot=button-group]:rounded-lg [&_svg:not([class*='size-'])]:size-3",
        "icon-sm":
          "size-7 rounded-[min(var(--radius-md),12px)] in-data-[slot=button-group]:rounded-lg",
        "icon-lg": "size-9",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  }
)

function Button({
  className,
  variant = "default",
  size = "default",
  asChild = false,
  ...props
}: ButtonProps) {
  const Comp = asChild ? Slot.Root : "button"

  return (
    <Comp
      data-slot="button"
      data-variant={variant}
      data-size={size}
      className={cn(buttonVariants({ variant, size, className }))}
      {...props}
    />
  )
}

type ButtonProps = React.ComponentProps<"button"> &
  VariantProps<typeof buttonVariants> & {
    asChild?: boolean
  }

export { Button, buttonVariants, type ButtonProps }
