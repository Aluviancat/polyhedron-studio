import { clsx, type ClassValue } from "clsx"
import { extendTailwindMerge } from "tailwind-merge"

/**
 * designsystem 自定义 shadow 刻度（tokens/theme.css @theme 块）。
 * 必须注册进 tailwind-merge，否则会被误判为 shadow-color 组，
 * 与 shadow-{color}（如 shadow-accent）冲突而被丢弃。
 */
const CUSTOM_SHADOW_SCALE = [
  "hard-sm",
  "hard-md",
  "hard-lg",
  "retro-card",
  "retro-panel",
  "vintage-highlight",
  "sticker-accent",
  "sticker-nebula",
]

const twMerge = extendTailwindMerge({
  extend: {
    classGroups: {
      shadow: [{ shadow: CUSTOM_SHADOW_SCALE }],
    },
  },
})

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}
