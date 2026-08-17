import { useEffect, useMemo, useRef, useState } from "react"
import type { PolyNet } from "@/lib/api"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { faceEdges, project3d, type ElementKind, type FoldFaces } from "./geometry"
import type { Selection } from "./PolyNetView"

function isRasterPayload(payload: string) {
  return payload.startsWith("data:image/") || /^[A-Za-z0-9+/]{40,}={0,2}$/.test(payload)
}

function rasterHref(payload: string) {
  return payload.startsWith("data:") ? payload : `data:image/png;base64,${payload}`
}

interface Props {
  net: PolyNet
  faces: FoldFaces
  selection: Selection | null
  focusSelection?: Selection | null
  highlighted: { faces: Set<string>; edges: Set<string>; vertices: Set<string> }
  conflict: { faces: Set<string>; edges: Set<string>; vertices: Set<string> }
  onHover: (type: ElementKind, id: string) => void
  onSelect: (type: ElementKind, id: string) => void
  onHoverLeave?: () => void
  onResetView?: () => void
  compact?: boolean
  showControls?: boolean
}

interface PointerState {
  x: number
  y: number
  type: string
  button: number
}

const DEFAULT_CUBE_VIEW = { yaw: -28, pitch: 18 }
const DEFAULT_TETRA_VIEW = { yaw: 75, pitch: -8 }
// Focus poses rotate the structure an extra 30deg to the right.  Right-drag
// is the established orbit gesture (yaw -= dx), so the offset is negative.
const FOCUS_YAW_OFFSET_DEG = -30
const INVERT_KEY = "polyhedron-invert-controls"

function defaultView(net: PolyNet) {
  return net.faces.length === 4 ? DEFAULT_TETRA_VIEW : DEFAULT_CUBE_VIEW
}

function vertex3d(net: PolyNet, faces: FoldFaces, vid: string): [number, number, number] | null {
  for (const face of net.faces) {
    const idx = face.vertices.indexOf(vid)
    const p = faces[face.id]?.vertices[idx]
    if (p) return p
  }
  return null
}

function edgeMid3d(net: PolyNet, faces: FoldFaces, edgeId: string): [number, number, number] | null {
  const edge = net.edges.find((e) => e.id === edgeId)
  if (!edge) return null
  const a = vertex3d(net, faces, edge.a)
  const b = vertex3d(net, faces, edge.b)
  if (!a || !b) return null
  return [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2]
}

function faceCenter3d(faces: FoldFaces, faceId: string): [number, number, number] | null {
  const pts = faces[faceId]?.vertices
  if (!pts || !pts.length) return null
  return [
    pts.reduce((s, p) => s + p[0], 0) / pts.length,
    pts.reduce((s, p) => s + p[1], 0) / pts.length,
    pts.reduce((s, p) => s + p[2], 0) / pts.length,
  ]
}

function modelCenter3d(faces: FoldFaces): [number, number, number] {
  const pts = Object.values(faces).flatMap((f) => f.vertices)
  if (!pts.length) return [0, 0, 0]
  return [
    pts.reduce((s, p) => s + p[0], 0) / pts.length,
    pts.reduce((s, p) => s + p[1], 0) / pts.length,
    pts.reduce((s, p) => s + p[2], 0) / pts.length,
  ]
}

function selectionPose(net: PolyNet, faces: FoldFaces, selection: Selection | null) {
  const center = modelCenter3d(faces)
  if (!selection) return { point: center, normal: [0, 0, 1] as [number, number, number] }

  let point: [number, number, number] = center
  if (selection.type === "face") point = faceCenter3d(faces, selection.id) ?? center
  else if (selection.type === "vertex") point = vertex3d(net, faces, selection.id) ?? center
  else point = edgeMid3d(net, faces, selection.id) ?? center

  // Convex solids: the outward direction of a face/vertex/edge is the
  // direction from the model centre to that structure.  Aligning this
  // vector to the viewport cannot accidentally face the opposite element.
  let nx = point[0] - center[0]
  let ny = point[1] - center[1]
  let nz = point[2] - center[2]
  const len = Math.hypot(nx, ny, nz) || 1
  nx /= len
  ny /= len
  nz /= len
  return { point, normal: [nx, ny, nz] as [number, number, number] }
}

function clamp(v: number, lo: number, hi: number) {
  return Math.max(lo, Math.min(hi, v))
}

function shortAngleDeg(from: number, to: number) {
  let d = (to - from) % 360
  if (d > 180) d -= 360
  if (d < -180) d += 360
  return d
}

export function PolySolidView({
  net,
  faces,
  selection,
  focusSelection = null,
  highlighted,
  conflict,
  onHover,
  onSelect,
  onHoverLeave,
  onResetView,
  compact = false,
  showControls = true,
}: Props) {
  const viewDefaults = defaultView(net)
  const [yaw, setYaw] = useState(viewDefaults.yaw)
  const [pitch, setPitch] = useState(viewDefaults.pitch)
  const [pan, setPan] = useState<[number, number]>([0, 0])
  const [invert, setInvert] = useState(() => {
    try {
      return localStorage.getItem(INVERT_KEY) === "1"
    } catch {
      return false
    }
  })
  const pointers = useRef(new Map<number, PointerState>())
  const capturedRef = useRef(new Set<number>())
  const modeRef = useRef<"rotate" | "pan" | null>(null)
  const panStartRef = useRef<[number, number] | null>(null)
  const lastCenterRef = useRef<[number, number]>([0, 0])
  const draggedRef = useRef(false)
  const cameraRafRef = useRef<number | null>(null)

  const baseScale = compact ? 78 : 108
  // Fixed user-unit annotations assume catalog-scale models: normalize by
  // first-face circumradius (fold-invariant → no animation jitter) so
  // image-pixel imported nets match; unit-edge cube radius √2/2 → factor 1.
  const scale = useMemo(() => {
    const first = Object.values(faces)[0]
    if (!first || first.vertices.length === 0) return baseScale
    const n = first.vertices.length
    const cx = first.vertices.reduce((s, v) => s + v[0], 0) / n
    const cy = first.vertices.reduce((s, v) => s + v[1], 0) / n
    const cz = first.vertices.reduce((s, v) => s + v[2], 0) / n
    let radius = 0
    for (const v of first.vertices) {
      radius = Math.max(radius, Math.hypot(v[0] - cx, v[1] - cy, v[2] - cz))
    }
    return radius > 1e-9 ? (baseScale * Math.SQRT1_2) / radius : baseScale
  }, [faces, baseScale])

  useEffect(() => {
    setYaw(viewDefaults.yaw)
    setPitch(viewDefaults.pitch)
    setPan([0, 0])
  }, [net.faces.length])

  const pose = useMemo(() => selectionPose(net, faces, focusSelection), [net, faces, focusSelection])
  const viewCenter = pose.point

  useEffect(() => {
    if (!focusSelection || !Object.keys(faces).length) return
    const desiredYaw = (() => {
      const [nx, ny, nz] = pose.normal
      const yaw0 = Math.atan2(nx, nz)
      const cy = Math.cos(yaw0)
      const sy = Math.sin(yaw0)
      const z1 = sy * nx + cy * nz
      const pitch0 = Math.atan2(ny, z1)
      return { yaw: (yaw0 * 180) / Math.PI + FOCUS_YAW_OFFSET_DEG, pitch: clamp((pitch0 * 180) / Math.PI + 30, -70, 70) }
    })()
    const startYaw = yaw
    const startPitch = pitch
    const deltaYaw = shortAngleDeg(startYaw, desiredYaw.yaw)
    const deltaPitch = desiredYaw.pitch - startPitch
    const duration = 380
    const start = performance.now()
    if (cameraRafRef.current !== null) cancelAnimationFrame(cameraRafRef.current)
    const step = (now: number) => {
      const t = clamp((now - start) / duration, 0, 1)
      const eased = 1 - Math.pow(1 - t, 3)
      setYaw(startYaw + deltaYaw * eased)
      setPitch(startPitch + deltaPitch * eased)
      if (t < 1) {
        cameraRafRef.current = requestAnimationFrame(step)
      }
    }
    cameraRafRef.current = requestAnimationFrame(step)
    return () => {
      if (cameraRafRef.current !== null) cancelAnimationFrame(cameraRafRef.current)
    }
  }, [focusSelection?.type, focusSelection?.id])

  const projected = useMemo(
    () => project3d(faces, yaw, pitch, scale, viewCenter),
    [faces, yaw, pitch, scale, viewCenter],
  )

  // Depth is only used for sorting.  Imported nets can have coordinates at
  // image-pixel scale (hundreds of units), so map depth back to [0.62, 1]
  // before using it as an opacity cue; front-most faces stay fully opaque.
  const depthMin = projected.length ? Math.min(...projected.map((p) => p.depth)) : 0
  const depthMax = projected.length ? Math.max(...projected.map((p) => p.depth)) : 0
  const depthT = (depth: number) =>
    depthMax - depthMin > 1e-9 ? (depth - depthMin) / (depthMax - depthMin) : 1
  // Front face stays near-opaque, hidden faces keep a faint see-through window
  // into their pattern.  Occluded faces are strictly weaker than front faces.
  const depthOpacity = (depth: number) => 0.62 + 0.38 * depthT(depth)
  const textureOpacity = (depth: number) => 0.32 + 0.54 * depthT(depth)

  const viewBox = useMemo(() => {
    let maxAbs = 1
    for (const item of projected) {
      for (const [x, y] of item.pts) {
        maxAbs = Math.max(maxAbs, Math.abs(x), Math.abs(y))
      }
    }
    return maxAbs + 18
  }, [projected])

  const clampedPan = useMemo<[number, number]>(() => {
    let minX = Infinity
    let maxX = -Infinity
    let minY = Infinity
    let maxY = -Infinity
    for (const item of projected) {
      for (const [x, y] of item.pts) {
        minX = Math.min(minX, x)
        maxX = Math.max(maxX, x)
        minY = Math.min(minY, y)
        maxY = Math.max(maxY, y)
      }
    }
    const loX = -viewBox + 8 - minX
    const hiX = viewBox - 8 - maxX
    const loY = -viewBox + 8 - minY
    const hiY = viewBox - 8 - maxY
    return [
      loX <= hiX ? clamp(pan[0], loX, hiX) : 0,
      loY <= hiY ? clamp(pan[1], loY, hiY) : 0,
    ]
  }, [projected, pan, viewBox])

  const panX = clampedPan[0]
  const panY = clampedPan[1]

  const colorFor = (type: ElementKind, id: string) => {
    if (selection?.type === type && selection.id === id) return "var(--color-ring)"
    const set = type === "face" ? highlighted.faces : type === "edge" ? highlighted.edges : highlighted.vertices
    if (set.has(id)) return "var(--color-accent)"
    const bad = type === "face" ? conflict.faces : type === "edge" ? conflict.edges : conflict.vertices
    if (bad.has(id)) return "var(--color-destructive)"
    return null
  }

  function pick(type: ElementKind, id: string, kind: "hover" | "select") {
    if (kind === "select" && draggedRef.current) return
    if (kind === "hover") onHover(type, id)
    else onSelect(type, id)
  }

  function applyRotate(dx: number, dy: number) {
    // OrbitControls-style unified signs: horizontal reference is
    // ``yaw -= dx``; vertical uses the same camera-orbit relation as
    // ``pitch += dy`` (drag down -> camera up -> view looks down).
    // Invert flips both axes together.
    const s = invert ? -1 : 1
    setYaw((v) => v - dx * 0.45 * s)
    setPitch((v) => clamp(v + dy * 0.45 * s, -70, 70))
  }

  function onPointerDown(e: React.PointerEvent<HTMLDivElement>) {
    if (e.button === 1) e.preventDefault()
    // Pointer capture is deferred until the pointer actually drags.  Capturing
    // on pointerdown retargets pointerup/click to this container and silently
    // suppresses onClick on face/edge/vertex children, so taps never selected
    // an edge or vertex in the solid viewport.
    pointers.current.set(e.pointerId, { x: e.clientX, y: e.clientY, type: e.pointerType, button: e.button })
    draggedRef.current = false
    if (e.pointerType === "mouse") {
      modeRef.current = e.button === 1 ? "rotate" : e.button === 0 ? "pan" : null
    } else if (pointers.current.size === 2) {
      modeRef.current = "pan"
      panStartRef.current = null
    } else {
      modeRef.current = "rotate"
    }
  }

  function onPointerMove(e: React.PointerEvent<HTMLDivElement>) {
    const prev = pointers.current.get(e.pointerId)
    if (!prev) return
    const dx = e.clientX - prev.x
    const dy = e.clientY - prev.y
    pointers.current.set(e.pointerId, { x: e.clientX, y: e.clientY, type: e.pointerType, button: e.button })
    if (!capturedRef.current.has(e.pointerId) && modeRef.current && Math.hypot(dx, dy) > 4) {
      try {
        e.currentTarget.setPointerCapture(e.pointerId)
        capturedRef.current.add(e.pointerId)
      } catch {
        /* noop */
      }
    }
    if (modeRef.current === "rotate" && (e.pointerType !== "mouse" || e.buttons === 4)) {
      applyRotate(dx, dy)
      if (Math.hypot(dx, dy) > 5) draggedRef.current = true
    } else if (modeRef.current === "pan") {
      if (e.pointerType !== "mouse" && pointers.current.size === 2) {
        const pts = [...pointers.current.values()]
        const cx = (pts[0].x + pts[1].x) / 2
        const cy = (pts[0].y + pts[1].y) / 2
        if (!panStartRef.current) {
          panStartRef.current = [cx, cy]
          lastCenterRef.current = [pan[0], pan[1]]
        } else {
          setPan([lastCenterRef.current[0] + (cx - panStartRef.current[0]) * 1.1, lastCenterRef.current[1] + (cy - panStartRef.current[1]) * 1.1])
        }
      } else {
        setPan((p) => [p[0] + dx * 1.35, p[1] + dy * 1.35])
      }
      if (Math.hypot(dx, dy) > 5) draggedRef.current = true
    }
  }

  function onPointerUp(e: React.PointerEvent<HTMLDivElement>) {
    pointers.current.delete(e.pointerId)
    capturedRef.current.delete(e.pointerId)
    if (e.pointerType === "touch") {
      modeRef.current = pointers.current.size === 2 ? "pan" : pointers.current.size === 1 ? "rotate" : null
    } else if (pointers.current.size === 0) {
      modeRef.current = null
    }
    window.setTimeout(() => {
      draggedRef.current = false
    }, 0)
  }

  function resetView() {
    setYaw(viewDefaults.yaw)
    setPitch(viewDefaults.pitch)
    setPan([0, 0])
    onResetView?.()
  }

  const pathFor = (pts: [number, number][]) =>
    pts.map((p, i) => `${i === 0 ? "M" : "L"}${(p[0] + panX).toFixed(1)},${(p[1] + panY).toFixed(1)}`).join(" ") + " Z"

  function renderPattern(faceId: string, pts: [number, number][]) {
    const face = net.faces.find((f) => f.id === faceId)
    const deco = face?.decoration
    if (!deco || !deco.payload) return null
    const clipId = `solid-${faceId}`
    const bbox = {
      minX: Math.min(...pts.map((p) => p[0] + panX)),
      minY: Math.min(...pts.map((p) => p[1] + panY)),
      maxX: Math.max(...pts.map((p) => p[0] + panX)),
      maxY: Math.max(...pts.map((p) => p[1] + panY)),
    }
    if (deco.kind === "raster" && isRasterPayload(deco.payload)) {
      if (pts.length === 4) {
        const [x0, y0] = pts[0]
        const [x1, y1] = pts[1]
        const [x3, y3] = pts[3]
        const a = (x1 - x0) / 100
        const b = (y1 - y0) / 100
        const c = (x3 - x0) / 100
        const d = (y3 - y0) / 100
        return (
          <g clipPath={`url(#${clipId})`} pointerEvents="none">
            <g transform={`matrix(${a} ${b} ${c} ${d} ${x0 + panX} ${y0 + panY})`}>
              <image href={rasterHref(deco.payload)} x={0} y={0} width={100} height={100} preserveAspectRatio="none" />
            </g>
          </g>
        )
      }
      return (
        <g clipPath={`url(#${clipId})`} pointerEvents="none">
          <image
            href={rasterHref(deco.payload)}
            x={bbox.minX}
            y={bbox.minY}
            width={bbox.maxX - bbox.minX}
            height={bbox.maxY - bbox.minY}
            preserveAspectRatio="xMidYMid slice"
          />
        </g>
      )
    }
    if (deco.kind === "svg" && deco.payload.startsWith("<svg") && pts.length === 4) {
      const [x0, y0] = pts[0]
      const [x1, y1] = pts[1]
      const [x3, y3] = pts[3]
      const a = (x1 - x0) / 100
      const b = (y1 - y0) / 100
      const c = (x3 - x0) / 100
      const d = (y3 - y0) / 100
      return (
        <g clipPath={`url(#${clipId})`} pointerEvents="none">
          <g
            transform={`matrix(${a} ${b} ${c} ${d} ${x0 + panX} ${y0 + panY})`}
            fill="none"
            stroke="var(--color-foreground)"
            dangerouslySetInnerHTML={{ __html: deco.payload.replace(/<svg[^>]*>|<\/svg>/g, "") }}
          />
        </g>
      )
    }
    if (deco.kind === "svg" && deco.payload.startsWith("<svg")) {
      const cx = pts.reduce((s, p) => s + p[0], 0) / pts.length + panX
      const cy = pts.reduce((s, p) => s + p[1], 0) / pts.length + panY
      const size = Math.max(bbox.maxX - bbox.minX, bbox.maxY - bbox.minY) * 0.7
      return (
        <g clipPath={`url(#${clipId})`} pointerEvents="none">
          <g
            transform={`translate(${cx},${cy}) scale(${(size / 100).toFixed(4)}) translate(-50,-50)`}
            fill="none"
            stroke="var(--color-foreground)"
            dangerouslySetInnerHTML={{ __html: deco.payload.replace(/<svg[^>]*>|<\/svg>/g, "") }}
          />
        </g>
      )
    }
    return null
  }

  return (
    <div
      className="relative w-full touch-none select-none"
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={onPointerUp}
      onPointerCancel={onPointerUp}
      onContextMenu={(e) => e.preventDefault()}
      onPointerLeave={() => onHoverLeave?.()}
    >
      <svg
        viewBox={`${-viewBox} ${-viewBox} ${viewBox * 2} ${viewBox * 2}`}
        className="h-auto w-full"
        preserveAspectRatio="xMidYMid meet"
      >
        <title>折叠后的立体</title>
        <defs>
          {net.faces.map((face) => {
            const item = projected.find((p) => p.faceId === face.id)
            if (!item) return null
            return (
              <clipPath key={face.id} id={`solid-${face.id}`}>
                <path d={pathFor(item.pts)} />
              </clipPath>
            )
          })}
        </defs>

        {projected.map(({ faceId, pts, depth }) => {
          const color = colorFor("face", faceId)
          const path = pathFor(pts)
          return (
            // Fill keeps the depth cue; the clipped texture stays at full
            // visibility (the pre-annotation behaviour) so the printed face
            // art never disappears under the structural overlay work.
            <g key={faceId}>
              <path
                data-element-type="face"
                data-element-id={faceId}
                d={path}
                fill={
                  color
                    ? `color-mix(in oklab, ${color} 24%, var(--color-card))`
                    : `color-mix(in oklab, var(--color-card) 90%, var(--color-muted))`
                }
                stroke="none"
                opacity={depthOpacity(depth)}
                className="cursor-pointer transition-[fill] duration-fast"
                onPointerEnter={() => pick("face", faceId, "hover")}
                onClick={() => pick("face", faceId, "select")}
              />
              <g opacity={textureOpacity(depth)}>{renderPattern(faceId, pts)}</g>
            </g>
          )
        })}

        {/* Occluded-face ghost pass: hidden faces keep a faint, multiply-blended
            copy of their pattern above the normal depth order.  White paper
            disappears in multiply mode, so only the printed strokes show
            through the face(s) in front; front-most face is excluded. */}
        {projected.map(({ faceId, pts, depth }) => {
          const t = depthT(depth)
          if (t >= 0.94) return null
          return (
            <g key={`ghost-${faceId}`} opacity={0.12 + 0.10 * t} pointerEvents="none" style={{ mixBlendMode: "multiply" }}>
              {renderPattern(faceId, pts)}
            </g>
          )
        })}

        {/* Face outlines are a dedicated annotation pass above all textures.
            Normal outlines draw first; significant face annotations draw last
            so a selected/highlighted ring can never be covered by a later
            ordinary outline. */}
        {projected.map(({ faceId, pts, depth }) => {
          const color = colorFor("face", faceId)
          if (color) return null
          const path = pathFor(pts)
          return (
            <g key={`face-annotation-${faceId}`} className="pointer-events-none" opacity={depthOpacity(depth)}>
              <path d={path} fill="none" stroke="var(--color-border)" strokeWidth={1.3} className="transition-[fill,stroke] duration-fast" />
            </g>
          )
        })}
        {projected.map(({ faceId, pts }) => {
          const color = colorFor("face", faceId)
          if (!color) return null
          const path = pathFor(pts)
          return (
            <g key={`face-annotation-significant-${faceId}`} className="pointer-events-none">
              <path d={path} fill="none" stroke="var(--color-background)" strokeWidth={5.6} />
              <path
                d={path}
                fill={`color-mix(in oklab, ${color} 18%, transparent)`}
                stroke={color}
                strokeWidth={3}
                className="transition-[fill,stroke] duration-fast"
              />
            </g>
          )
        })}

        {net.faces.map((face) => {
          const pts3 = faces[face.id]?.vertices ?? []
          return faceEdges(net, face.id).map((edgeId, i) => {
            const a = pts3[i]
            const b = pts3[(i + 1) % pts3.length]
            if (!a || !b) return null
            const color = colorFor("edge", edgeId)
            if (color) return null
            const proj = project3d({ [face.id]: { vertices: [a, b], normal: [0, 0, 1] } }, yaw, pitch, scale, viewCenter)[0]
            const p0: [number, number] = [proj.pts[0][0] + panX, proj.pts[0][1] + panY]
            const p1: [number, number] = [proj.pts[1][0] + panX, proj.pts[1][1] + panY]
            return (
              <g key={`${edgeId}-${face.id}`}>
                <line x1={p0[0]} y1={p0[1]} x2={p1[0]} y2={p1[1]} stroke="var(--color-border)" strokeWidth={1} pointerEvents="none" />
                <line
                  data-element-type="edge"
                  data-element-id={edgeId}
                  x1={p0[0]} y1={p0[1]} x2={p1[0]} y2={p1[1]}
                  stroke="transparent" strokeWidth={12} className="cursor-pointer"
                  onPointerEnter={() => pick("edge", edgeId, "hover")}
                  onClick={() => pick("edge", edgeId, "select")}
                />
              </g>
            )
          })
        })}
        {net.faces.map((face) => {
          const pts3 = faces[face.id]?.vertices ?? []
          return faceEdges(net, face.id).map((edgeId, i) => {
            const a = pts3[i]
            const b = pts3[(i + 1) % pts3.length]
            if (!a || !b) return null
            const color = colorFor("edge", edgeId)
            if (!color) return null
            const proj = project3d({ [face.id]: { vertices: [a, b], normal: [0, 0, 1] } }, yaw, pitch, scale, viewCenter)[0]
            const p0: [number, number] = [proj.pts[0][0] + panX, proj.pts[0][1] + panY]
            const p1: [number, number] = [proj.pts[1][0] + panX, proj.pts[1][1] + panY]
            return (
              <g key={`${edgeId}-${face.id}-significant`}>
                <line x1={p0[0]} y1={p0[1]} x2={p1[0]} y2={p1[1]} stroke="var(--color-background)" strokeWidth={7} pointerEvents="none" />
                <line x1={p0[0]} y1={p0[1]} x2={p1[0]} y2={p1[1]} stroke={color} strokeWidth={3} strokeDasharray={color === "var(--color-destructive)" ? "5 4" : undefined} pointerEvents="none" />
                <line
                  data-element-type="edge"
                  data-element-id={edgeId}
                  x1={p0[0]} y1={p0[1]} x2={p1[0]} y2={p1[1]}
                  stroke="transparent" strokeWidth={12} className="cursor-pointer"
                  onPointerEnter={() => pick("edge", edgeId, "hover")}
                  onClick={() => pick("edge", edgeId, "select")}
                />
              </g>
            )
          })
        })}

        {net.faces.map((face) => {
          const pts3 = faces[face.id]?.vertices ?? []
          return face.vertices.map((vid, i) => {
            const p = pts3[i]
            if (!p) return null
            const color = colorFor("vertex", vid)
            if (color) return null
            const proj = project3d({ [face.id]: { vertices: [p], normal: [0, 0, 1] } }, yaw, pitch, scale, viewCenter)[0]
            const px = proj.pts[0][0] + panX
            const py = proj.pts[0][1] + panY
            return (
              <g key={`${vid}-${face.id}`}>
                <circle cx={px} cy={py} r={2.5} fill="var(--color-card)" stroke="var(--color-border)" />
                <circle
                  data-element-type="vertex"
                  data-element-id={vid}
                  cx={px} cy={py} r={12} fill="transparent" className="cursor-pointer"
                  onPointerEnter={() => pick("vertex", vid, "hover")}
                  onClick={() => pick("vertex", vid, "select")}
                />
              </g>
            )
          })
        })}
        {net.faces.map((face) => {
          const pts3 = faces[face.id]?.vertices ?? []
          return face.vertices.map((vid, i) => {
            const p = pts3[i]
            if (!p) return null
            const color = colorFor("vertex", vid)
            if (!color) return null
            const proj = project3d({ [face.id]: { vertices: [p], normal: [0, 0, 1] } }, yaw, pitch, scale, viewCenter)[0]
            const px = proj.pts[0][0] + panX
            const py = proj.pts[0][1] + panY
            return (
              <g key={`${vid}-${face.id}-significant`}>
                <circle cx={px} cy={py} r={7.1} fill="var(--color-background)" stroke="var(--color-background)" strokeWidth={2.2} pointerEvents="none" />
                <circle cx={px} cy={py} r={4.5} fill={color} stroke={color} />
                <circle
                  data-element-type="vertex"
                  data-element-id={vid}
                  cx={px} cy={py} r={12} fill="transparent" className="cursor-pointer"
                  onPointerEnter={() => pick("vertex", vid, "hover")}
                  onClick={() => pick("vertex", vid, "select")}
                />
              </g>
            )
          })
        })}
      </svg>

      {showControls && (
        <>
          <div
            className="absolute right-2 top-2 flex gap-1"
            onPointerDown={(e) => e.stopPropagation()}
            onPointerUp={(e) => e.stopPropagation()}
          >
            <Button type="button" variant={invert ? "aurora" : "outline"} size="xs" onClick={() => { setInvert((v) => { const next = !v; try { localStorage.setItem(INVERT_KEY, next ? "1" : "0") } catch { /* noop */ } return next }) }}>
              反向
            </Button>
            <Button type="button" variant="outline" size="xs" onClick={resetView}>
              复位
            </Button>
          </div>
          <p className="pointer-events-none mt-1 text-center text-[10px] text-muted-foreground">
            {navigator.maxTouchPoints > 0 ? "单指旋转 · 双指平移 · 点按选择" : "中键旋转 · 左键平移 · 点击选择"}
            {invert && " · 反向"}
          </p>
          {focusSelection && <Badge className="absolute left-2 top-2">观察中心</Badge>}
        </>
      )}
    </div>
  )
}
