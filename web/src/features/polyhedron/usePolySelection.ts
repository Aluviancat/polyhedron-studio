import { useMemo, useState } from "react"
import type { ElementKind } from "./geometry"
import type { Selection } from "./PolyNetView"

export function usePolySelection() {
  const [selected, setSelected] = useState<Selection | null>(null)
  const [hovered, setHovered] = useState<Selection | null>(null)

  const active = useMemo<Selection | null>(() => selected ?? hovered, [selected, hovered])

  function hover(type: ElementKind, id: string) {
    setHovered({ type, id })
  }

  function select(type: ElementKind, id: string) {
    setSelected((current) => {
      if (current?.type === type && current.id === id) return null
      return { type, id }
    })
    setHovered({ type, id })
  }

  function clearHover() {
    setHovered(null)
  }

  function clearAll() {
    setSelected(null)
    setHovered(null)
  }

  return { selected, hovered, active, hover, select, clearHover, clearAll }
}
