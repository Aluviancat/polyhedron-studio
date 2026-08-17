import type { PolyNet, PolyRelation } from "@/lib/api"

export type ElementKind = "face" | "edge" | "vertex"

export function netBounds(net: PolyNet) {
  if (!net.vertices.length) return { minX: 0, minY: 0, maxX: 1, maxY: 1 }
  const xs = net.vertices.map((v) => v.x)
  const ys = net.vertices.map((v) => v.y)
  return {
    minX: Math.min(...xs),
    minY: Math.min(...ys),
    maxX: Math.max(...xs),
    maxY: Math.max(...ys),
  }
}

export function facePoints(net: PolyNet, faceId: string): [number, number][] {
  const face = net.faces.find((f) => f.id === faceId)
  if (!face) return []
  return face.vertices.map((vid) => {
    const v = net.vertices.find((x) => x.id === vid)
    return v ? [v.x, v.y] : [0, 0]
  })
}

export function faceCenter(net: PolyNet, faceId: string): [number, number] {
  const pts = facePoints(net, faceId)
  if (!pts.length) return [0, 0]
  return [
    pts.reduce((s, p) => s + p[0], 0) / pts.length,
    pts.reduce((s, p) => s + p[1], 0) / pts.length,
  ]
}

export function edgeEndpoints(net: PolyNet, edgeId: string): [[number, number], [number, number]] | null {
  const edge = net.edges.find((e) => e.id === edgeId)
  if (!edge) return null
  const a = net.vertices.find((v) => v.id === edge.a)
  const b = net.vertices.find((v) => v.id === edge.b)
  if (!a || !b) return null
  return [[a.x, a.y], [b.x, b.y]]
}

export function edgeMidpoint(net: PolyNet, edgeId: string): [number, number] | null {
  const ends = edgeEndpoints(net, edgeId)
  if (!ends) return null
  return [(ends[0][0] + ends[1][0]) / 2, (ends[0][1] + ends[1][1]) / 2]
}

export function faceEdges(net: PolyNet, faceId: string): string[] {
  const face = net.faces.find((f) => f.id === faceId)
  if (!face) return []
  const out: string[] = []
  for (let i = 0; i < face.vertices.length; i++) {
    const a = face.vertices[i]
    const b = face.vertices[(i + 1) % face.vertices.length]
    const key = [a, b].sort().join("|")
    const edge = net.edges.find((e) => `${[e.a, e.b].sort().join("|")}` === key)
    if (edge) out.push(edge.id)
  }
  return out
}

export function relationText(rel: PolyRelation | null, kind: ElementKind): string[] {
  if (!rel) return []
  if (kind === "face") {
    const opp = Array.isArray(rel.opposite_faces) ? (rel.opposite_faces as string[]) : []
    const adj = Array.isArray(rel.adjacent_faces) ? (rel.adjacent_faces as string[]) : []
    return [
      `相对面：${opp.length ? `${opp.length} 个` : "无（四面体无相对面）"}`,
      `相邻面：${adj.length} 个`,
    ]
  }
  if (kind === "vertex") {
    const merged = Array.isArray(rel.merged_net_vertices)
      ? (rel.merged_net_vertices as string[])
      : []
    const faces = Array.isArray(rel.incident_faces) ? (rel.incident_faces as string[]) : []
    return [
      `折叠后重合平面顶点：${merged.length} 个`,
      `该空间顶点连接的面：${faces.length} 个`,
    ]
  }
  const merged = Array.isArray(rel.merged_net_edges) ? (rel.merged_net_edges as string[]) : []
  const faces = Array.isArray(rel.adjacent_faces) ? (rel.adjacent_faces as string[]) : []
  return [
    `折叠后重合平面边：${merged.length} 条`,
    `该空间边相邻的面：${faces.length} 个`,
  ]
}

export function elementOrdinal(net: PolyNet, type: ElementKind, id: string): number | null {
  if (type === "face") {
    const idx = net.faces.findIndex((f) => f.id === id)
    return idx >= 0 ? idx + 1 : null
  }
  if (type === "edge") {
    const idx = net.edges.findIndex((e) => e.id === id)
    return idx >= 0 ? idx + 1 : null
  }
  const idx = net.vertices.findIndex((v) => v.id === id)
  return idx >= 0 ? idx + 1 : null
}

export function elementLabel(net: PolyNet, type: ElementKind, id: string): string {
  const ordinal = elementOrdinal(net, type, id)
  const name = type === "face" ? "面" : type === "edge" ? "边" : "点"
  return ordinal === null ? name : `${name} ${ordinal}`
}

export function svgPathFromPoints(pts: [number, number][], view: ReturnType<typeof netBounds>, pad = 24) {
  const w = Math.max(view.maxX - view.minX, 1)
  const h = Math.max(view.maxY - view.minY, 1)
  const sx = (x: number) => pad + ((x - view.minX) / w) * 300
  const sy = (y: number) => 340 - (pad + ((y - view.minY) / h) * 300)
  return {
    path: pts.map((p, i) => `${i === 0 ? "M" : "L"}${sx(p[0]).toFixed(1)},${sy(p[1]).toFixed(1)}`).join(" ") + " Z",
    sx,
    sy,
  }
}

export type FoldFaces = Record<string, { vertices: [number, number, number][]; normal: [number, number, number] }>

export function project3d(
  faces: FoldFaces,
  yawDeg: number,
  pitchDeg: number,
  scale = 1,
  center: [number, number, number] = [0, 0, 0],
): Array<{ faceId: string; pts: [number, number][]; depth: number }> {
  const yaw = (yawDeg * Math.PI) / 180
  const pitch = (pitchDeg * Math.PI) / 180
  const cy = Math.cos(yaw)
  const sy = Math.sin(yaw)
  const cp = Math.cos(pitch)
  const sp = Math.sin(pitch)
  const out: Array<{ faceId: string; pts: [number, number][]; depth: number }> = []
  for (const [faceId, face] of Object.entries(faces)) {
    const pts: [number, number][] = []
    let depthSum = 0
    for (const [x, y, z] of face.vertices) {
      const tx = x - center[0]
      const ty = y - center[1]
      const tz = z - center[2]
      const x1 = cy * tx - sy * tz
      const z1 = sy * tx + cy * tz
      const y1 = cp * ty - sp * z1
      const z2 = sp * ty + cp * z1
      pts.push([x1 * scale, -y1 * scale])
      depthSum += z2
    }
    out.push({ faceId, pts, depth: depthSum / pts.length })
  }
  return out.sort((a, b) => a.depth - b.depth)
}
