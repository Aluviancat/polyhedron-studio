import { useEffect, useMemo, useRef, useState } from "react"
import { api, type PolyKeyframe, type PolyNet } from "@/lib/api"
import type { FoldFaces } from "./geometry"

function foldDataToFaces(data: Record<string, unknown>): FoldFaces {
  const raw = data.face_vertices_3d as Record<string, [number, number, number][]> | undefined
  const out: FoldFaces = {}
  if (!raw) return out
  for (const [faceId, verts] of Object.entries(raw)) {
    out[faceId] = { vertices: verts, normal: [0, 0, 1] }
  }
  return out
}

export function useFoldedNet(net: PolyNet | null) {
  const [foldData, setFoldData] = useState<Record<string, unknown> | null>(null)
  const [stableFaces, setStableFaces] = useState<FoldFaces>({})
  const [mode, setMode] = useState<"folded" | "unfolded">("folded")
  const [frames, setFrames] = useState<PolyKeyframe[]>([])
  const [frameIndex, setFrameIndex] = useState(0)
  const [animating, setAnimating] = useState(false)
  const rafRef = useRef<number | null>(null)

  useEffect(() => {
    setFrames([])
    setFrameIndex(0)
    setAnimating(false)
    setStableFaces({})
    setMode("folded")
    if (!net) return
    let cancelled = false
    api
      .polyFold(net, 24)
      .then((data) => {
        if (cancelled) return
        setFoldData(data)
        const next = foldDataToFaces(data)
        setStableFaces(next)
        setMode("folded")
      })
      .catch(() => {
        if (!cancelled) setFoldData(null)
      })
    return () => {
      cancelled = true
      if (rafRef.current !== null) cancelAnimationFrame(rafRef.current)
    }
  }, [net])

  const faces = useMemo<FoldFaces>(() => {
    if (animating && frames.length && frameIndex >= 0 && frameIndex < frames.length) {
      return frames[frameIndex].faces as FoldFaces
    }
    return stableFaces
  }, [animating, frames, frameIndex, stableFaces])

  async function animate(direction: "fold" | "unfold") {
    if (!net || animating) return
    setAnimating(true)
    try {
      const data = await api.polyKeyframes(net, direction, 24)
      const kf = data.frames
      if (!kf.length) {
        setAnimating(false)
        return
      }
      setFrames(kf)
      setFrameIndex(0)
      const start = performance.now()
      const duration = direction === "fold" ? 1400 : 1200
      const step = (now: number) => {
        const t = Math.min(1, (now - start) / duration)
        const eased = 1 - Math.pow(1 - t, 3)
        const index = Math.min(kf.length - 1, Math.round(eased * (kf.length - 1)))
        setFrameIndex(index)
        if (t < 1) {
          rafRef.current = requestAnimationFrame(step)
        } else {
          setStableFaces(kf[kf.length - 1].faces as FoldFaces)
          setMode(direction === "fold" ? "folded" : "unfolded")
          setFrames([])
          setFrameIndex(0)
          setAnimating(false)
        }
      }
      rafRef.current = requestAnimationFrame(step)
    } catch {
      setAnimating(false)
    }
  }

  return {
    foldData,
    faces,
    mode,
    animating,
    animate,
  }
}
