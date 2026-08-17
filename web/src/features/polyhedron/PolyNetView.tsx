import { useMemo, type ReactNode } from "react"
import type { PolyNet } from "@/lib/api"
import { edgeEndpoints, facePoints, netBounds, type ElementKind } from "./geometry"

export interface Selection {
  type: ElementKind
  id: string
}

function isRasterPayload(payload: string) {
  return payload.startsWith("data:image/") || /^[A-Za-z0-9+/]{40,}={0,2}$/.test(payload)
}

function rasterHref(payload: string) {
  return payload.startsWith("data:") ? payload : `data:image/png;base64,${payload}`
}

interface Props {
  net: PolyNet
  selection: Selection | null
  highlighted: { faces: Set<string>; edges: Set<string>; vertices: Set<string> }
  conflict: { faces: Set<string>; edges: Set<string>; vertices: Set<string> }
  onHover: (type: ElementKind, id: string) => void
  onSelect: (type: ElementKind, id: string) => void
  onHoverLeave?: () => void
  compact?: boolean
  children?: ReactNode
}

export function PolyNetView({ net, selection, highlighted, conflict, onHover, onSelect, onHoverLeave, compact = false, children }: Props) {
  const bounds = useMemo(() => netBounds(net), [net])
  const w = Math.max(bounds.maxX - bounds.minX, 1)
  const h = Math.max(bounds.maxY - bounds.minY, 1)
  const pad = 28
  const canvas = compact ? 260 : 360
  // One uniform scale for both axes; the viewBox grows in the larger axis.
  // This keeps every square face 1:1 and shared edge lengths identical.
  const scale = canvas / Math.max(w, h)
  const viewW = w * scale + pad * 2
  const viewH = h * scale + pad * 2
  const sx = (x: number) => pad + (x - bounds.minX) * scale
  const sy = (y: number) => pad + (bounds.maxY - y) * scale

  const selectedColor = (type: ElementKind, id: string) => {
    if (selection?.type === type && selection.id === id) return "var(--color-ring)"
    const set = type === "face" ? highlighted.faces : type === "edge" ? highlighted.edges : highlighted.vertices
    if (set.has(id)) return "var(--color-accent)"
    const bad = type === "face" ? conflict.faces : type === "edge" ? conflict.edges : conflict.vertices
    if (bad.has(id)) return "var(--color-destructive)"
    return null
  }

  return (
    <svg
      viewBox={`0 0 ${viewW} ${viewH}`}
      className="h-auto w-full select-none touch-none"
      role="img"
      aria-label={`平面展开图 ${net.name}`}
      onPointerLeave={() => onHoverLeave?.()}
    >
      <title>{net.name}</title>
      <defs>
        {net.faces.map((face) => {
          const pts = facePoints(net, face.id)
          const path = pts
            .map((p, i) => `${i === 0 ? "M" : "L"}${sx(p[0]).toFixed(1)},${sy(p[1]).toFixed(1)}`)
            .join(" ") + " Z"
          return (
            <clipPath key={face.id} id={`net-${face.id}`}>
              <path d={path} />
            </clipPath>
          )
        })}
      </defs>
      {net.faces.map((face) => {
        const pts = facePoints(net, face.id)
        const color = selectedColor("face", face.id)
        const path = pts
          .map((p, i) => `${i === 0 ? "M" : "L"}${sx(p[0]).toFixed(1)},${sy(p[1]).toFixed(1)}`)
          .join(" ") + " Z"
        return (
          <g key={face.id}>
            {/* Layer order: face fill -> clipped texture -> face border/highlight.
                The texture must never cover the structural annotations. */}
            <path
              data-element-type="face"
              data-element-id={face.id}
              d={path}
              fill={
                color
                  ? `color-mix(in oklab, ${color} 24%, var(--color-card))`
                  : "color-mix(in oklab, var(--color-card) 96%, var(--color-muted))"
              }
              stroke="none"
              className="cursor-pointer transition-[fill] duration-fast"
              onPointerEnter={() => onHover("face", face.id)}
              onClick={() => onSelect("face", face.id)}
            />
            {(() => {
              const deco = face.decoration
              if (!deco || !deco.payload) return null
              if (pts.length < 3) return null
              const [x0, y0] = [sx(pts[0][0]), sy(pts[0][1])]
              const [x1, y1] = [sx(pts[1][0]), sy(pts[1][1])]
              const p3 = pts.length >= 4 ? pts[3] : pts[2]
              const [x3, y3] = [sx(p3[0]), sy(p3[1])]
              const a = (x1 - x0) / 100
              const b = (y1 - y0) / 100
              const c = (x3 - x0) / 100
              const d = (y3 - y0) / 100
              const matrix = `matrix(${a} ${b} ${c} ${d} ${x0} ${y0})`
              if (deco.kind === "svg" && deco.payload.startsWith("<svg")) {
                return (
                  <g clipPath={`url(#net-${face.id})`} pointerEvents="none">
                    <g
                      transform={matrix}
                      fill="none"
                      stroke="var(--color-foreground)"
                      dangerouslySetInnerHTML={{ __html: deco.payload.replace(/<svg[^>]*>|<\/svg>/g, "") }}
                    />
                  </g>
                )
              }
              if (deco.kind === "raster" && isRasterPayload(deco.payload)) {
                return (
                  <g clipPath={`url(#net-${face.id})`} pointerEvents="none">
                    <g transform={matrix}>
                      <image href={rasterHref(deco.payload)} x={0} y={0} width={100} height={100} preserveAspectRatio="none" />
                    </g>
                  </g>
                )
              }
              return null
            })()}
          </g>
        )
      })}

      {/* Structural annotations are a separate pass above every face texture:
          face outlines first, then edges, then vertices (points stay on top). */}
      {net.faces.map((face) => {
        const pts = facePoints(net, face.id)
        const color = selectedColor("face", face.id)
        const path = pts
          .map((p, i) => `${i === 0 ? "M" : "L"}${sx(p[0]).toFixed(1)},${sy(p[1]).toFixed(1)}`)
          .join(" ") + " Z"
        const selected = selection?.type === "face" && selection.id === face.id
        return (
          <g key={`face-annotation-${face.id}`} className="pointer-events-none">
            {(selected || color) && <path d={path} fill="none" stroke="var(--color-background)" strokeWidth={5.5} />}
            <path
              d={path}
              fill={color ? `color-mix(in oklab, ${color} 22%, transparent)` : "none"}
              stroke={color ?? "var(--color-border)"}
              strokeWidth={selected ? 3.5 : 1.6}
              className="transition-[fill,stroke] duration-fast"
            />
          </g>
        )
      })}

      {net.edges.map((edge) => {
        const ends = edgeEndpoints(net, edge.id)
        if (!ends) return null
        const color = selectedColor("edge", edge.id)
        const mid = [(ends[0][0] + ends[1][0]) / 2, (ends[0][1] + ends[1][1]) / 2] as const
        return (
          <g key={edge.id}>
            {color && (
              <line
                x1={sx(ends[0][0])}
                y1={sy(ends[0][1])}
                x2={sx(ends[1][0])}
                y2={sy(ends[1][1])}
                stroke="var(--color-background)"
                strokeWidth={7}
                className="pointer-events-none"
              />
            )}
            <line
              x1={sx(ends[0][0])}
              y1={sy(ends[0][1])}
              x2={sx(ends[1][0])}
              y2={sy(ends[1][1])}
              stroke={color ?? "var(--color-border)"}
              strokeWidth={color ? 3 : 1.2}
              strokeDasharray={color === "var(--color-destructive)" ? "5 4" : undefined}
              className="pointer-events-none"
            />
            <line
              data-element-type="edge"
              data-element-id={edge.id}
              x1={sx(ends[0][0])}
              y1={sy(ends[0][1])}
              x2={sx(ends[1][0])}
              y2={sy(ends[1][1])}
              stroke="transparent"
              strokeWidth={14}
              className="cursor-pointer"
              onPointerEnter={() => onHover("edge", edge.id)}
              onClick={() => onSelect("edge", edge.id)}
            />
            {(highlighted.edges.has(edge.id) || conflict.edges.has(edge.id) || selection?.id === edge.id) && (
              <>
                <circle cx={sx(mid[0])} cy={sy(mid[1])} r={6.5} fill="var(--color-background)" pointerEvents="none" />
                <circle cx={sx(mid[0])} cy={sy(mid[1])} r={4} fill={color ?? "var(--color-accent)"} pointerEvents="none" />
              </>
            )}
          </g>
        )
      })}

      {net.vertices.map((v) => {
        const color = selectedColor("vertex", v.id)
        const r = color ? 5.5 : 3
        return (
          <g key={v.id}>
            {color && <circle cx={sx(v.x)} cy={sy(v.y)} r={r + 2.6} fill="var(--color-background)" stroke="var(--color-background)" strokeWidth={2.2} pointerEvents="none" />}
            <circle cx={sx(v.x)} cy={sy(v.y)} r={r} fill={color ?? "var(--color-card)"} stroke={color ?? "var(--color-border)"} strokeWidth={1.4} />
            <circle
              data-element-type="vertex"
              data-element-id={v.id}
              cx={sx(v.x)}
              cy={sy(v.y)}
              r={12}
              fill="transparent"
              className="cursor-pointer"
              onPointerEnter={() => onHover("vertex", v.id)}
              onClick={() => onSelect("vertex", v.id)}
            />
          </g>
        )
      })}
      {children}
    </svg>
  )
}
