import * as React from "react"
import { cva, type VariantProps } from "class-variance-authority"

import { cn } from "@/lib/utils"

const alertVariants = cva(
  // vintage poster card: 厚 2px 边 + 硬偏移阴影 + cream/space-travel 调色
  "relative w-full rounded-md border-2 p-4 [&>svg]:absolute [&>svg]:left-4 [&>svg]:top-4 [&>svg+div]:translate-y-[-3px] [&>svg~*]:pl-7",
  {
    variants: {
      variant: {
        default:
          "border bg-card text-foreground shadow-hard-md",
        success:
          "border-success bg-success/10 text-foreground [&>svg]:text-success shadow-hard-md shadow-success",
        warning:
          "border-warning bg-warning/10 text-foreground [&>svg]:text-warning shadow-hard-md shadow-warning",
        error:
          "border-destructive bg-destructive/10 text-foreground [&>svg]:text-destructive shadow-hard-md shadow-destructive",
        // space-travel 装饰 variants — 仿 button/badge aurora/nebula
        aurora:
          "border-2 border-accent bg-gradient-to-br from-accent/20 via-warning/15 to-secondary/20 text-foreground [&>svg]:text-accent shadow-hard-md shadow-accent",
        nebula:
          "border-2 border-destructive bg-gradient-to-br from-warning/25 to-destructive/20 text-foreground [&>svg]:text-destructive shadow-hard-md shadow-destructive",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
)

export interface AlertProps
  extends React.HTMLAttributes<HTMLDivElement>,
    VariantProps<typeof alertVariants> {}

export const Alert = React.forwardRef<HTMLDivElement, AlertProps>(
  ({ className, variant, role = "alert", ...props }, ref) => (
    <div
      ref={ref}
      role={role}
      data-slot="alert"
      data-variant={variant}
      className={cn(alertVariants({ variant }), className)}
      {...props}
    />
  )
)
Alert.displayName = "Alert"

export const AlertTitle = React.forwardRef<
  HTMLHeadingElement,
  React.HTMLAttributes<HTMLHeadingElement>
>(({ className, ...props }, ref) => (
  <h5
    ref={ref}
    data-slot="alert-title"
    className={cn("mb-1 font-semibold leading-none tracking-tight", className)}
    {...props}
  />
))
AlertTitle.displayName = "AlertTitle"

export const AlertDescription = React.forwardRef<
  HTMLParagraphElement,
  React.HTMLAttributes<HTMLParagraphElement>
>(({ className, ...props }, ref) => (
  <div
    ref={ref}
    data-slot="alert-description"
    className={cn("text-sm [&_p]:leading-relaxed", className)}
    {...props}
  />
))
AlertDescription.displayName = "AlertDescription"
