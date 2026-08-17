import { useEffect, useMemo, useRef, useState } from "react"
import { api, type PolyCatalog, type PolyNet, type PolyParseResult, type PolyRelation } from "@/lib/api"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Kbd } from "@/components/ui/kbd"
import { Separator } from "@/components/ui/separator"
import { PolyNetView } from "@/features/polyhedron/PolyNetView"
import { PolySolidView } from "@/features/polyhedron/PolySolidView"
import { useFoldedNet } from "@/features/polyhedron/useFoldedNet"
import { usePolySelection } from "@/features/polyhedron/usePolySelection"
import { elementLabel, relationText } from "@/features/polyhedron/geometry"

const EMPTY_HL = { faces: new Set<string>(), edges: new Set<string>(), vertices: new Set<string>() }

export function PolyhedronStudioPage() {
  const [catalog, setCatalog] = useState<PolyCatalog | null>(null)
  const [net, setNet] = useState<PolyNet | null>(null)
  const [solidKind, setSolidKind] = useState<"cube" | "tetra" | "">("")
  const [relation, setRelation] = useState<PolyRelation | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [cubeIndex, setCubeIndex] = useState(0)
  const [importing, setImporting] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)
  const selection = usePolySelection()
  const { faces, mode, animating, animate } = useFoldedNet(net)
  const active = selection.active

  useEffect(() => {
    api
      .polyCatalog()
      .then((data) => {
        setCatalog(data)
        setNet(data.sample_cube.net)
        setSolidKind("cube")
      })
      .catch((e) => setError(String(e)))
  }, [])

  useEffect(() => {
    let cancelled = false
    if (!net || !active) {
      setRelation(null)
      return
    }
    api
      .polyQuery(net, active.type, active.id)
      .then((rel) => { if (!cancelled) setRelation(rel) })
      .catch(() => { if (!cancelled) setRelation(null) })
    return () => { cancelled = true }
  }, [net, active])

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (e.metaKey || e.ctrlKey || e.altKey) return
      const k = e.key.toLowerCase()
      if (k === "f") void animate("fold")
      if (k === "u") void animate("unfold")
    }
    window.addEventListener("keydown", onKey)
    return () => window.removeEventListener("keydown", onKey)
  }, [animate])

  function chooseNet(next: PolyNet, _name: string, kind: "cube" | "tetra") {
    setNet(next)
    setSolidKind(kind)
    setRelation(null)
    setError(null)
    selection.clearAll()
  }

  async function onImportFile(file: File) {
    setImporting(true)
    setError(null)
    try {
      const res = await api.polyImport(file, "auto")
      if (!res.ok) throw new Error(res.error || "导入失败")
      const parsed: PolyParseResult = res.data
      if (!parsed.net) {
        setError(parsed.warnings.join("；") || "未能识别出展开图")
        return
      }
      const kind: "cube" | "tetra" = parsed.net.faces.length === 4 ? "tetra" : "cube"
      chooseNet(parsed.net, `imported-${kind}`, kind)
    } catch (e) {
      setError(String(e))
    } finally {
      setImporting(false)
    }
  }

  const highlighted = useMemo(() => {
    if (!relation || !active) return EMPTY_HL
    const faces = new Set<string>()
    const edges = new Set<string>()
    const vertices = new Set<string>()
    if (active.type === "face") {
      faces.add(active.id)
      for (const f of (relation.opposite_faces as string[]) ?? []) faces.add(f)
    } else if (active.type === "vertex") {
      vertices.add(active.id)
      for (const v of (relation.merged_net_vertices as string[]) ?? []) vertices.add(v)
      for (const f of (relation.incident_faces as string[]) ?? []) faces.add(f)
    } else if (active.type === "edge") {
      edges.add(active.id)
      for (const e of (relation.merged_net_edges as string[]) ?? []) edges.add(e)
      for (const f of (relation.adjacent_faces as string[]) ?? []) faces.add(f)
    }
    return { faces, edges, vertices }
  }, [relation, active])

  if (!net) {
    return <div className="p-8 text-muted-foreground">加载展开图图谱中…</div>
  }

  const relationLines = relationText(relation, active?.type ?? "face")

  return (
    <div className="space-y-3">
      <header className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-xl font-bold">空间训练</h2>
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          <Kbd>F</Kbd>折叠
          <Kbd>U</Kbd>展开
          <Badge>{mode === "folded" ? "立体" : "展开"}</Badge>
        </div>
      </header>

      {error && (
        <Alert variant="error" className="py-2">
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      <div className="flex flex-wrap items-center gap-2">
        <Button variant={solidKind === "cube" ? "aurora" : "outline"} size="sm" onClick={() => catalog && chooseNet(catalog.sample_cube.net, catalog.sample_cube.id, "cube")}>
          正方体示例
        </Button>
        <Button variant={solidKind === "tetra" ? "aurora" : "outline"} size="sm" onClick={() => catalog && chooseNet(catalog.sample_tetra.net, catalog.sample_tetra.id, "tetra")}>
          四面体示例
        </Button>
        {catalog && solidKind === "cube" && (
          <>
            <Separator orientation="vertical" className="hidden h-6 sm:block" />
            <Button variant="outline" size="sm" onClick={() => { const i = (cubeIndex - 1 + catalog.cube_nets.length) % catalog.cube_nets.length; setCubeIndex(i); chooseNet(catalog.cube_nets[i].net, catalog.cube_nets[i].name, "cube") }}>
              上一网
            </Button>
            <Badge>{cubeIndex + 1}/{catalog.cube_nets.length}</Badge>
            <Button variant="outline" size="sm" onClick={() => { const i = (cubeIndex + 1) % catalog.cube_nets.length; setCubeIndex(i); chooseNet(catalog.cube_nets[i].net, catalog.cube_nets[i].name, "cube") }}>
              下一网
            </Button>
          </>
        )}
        <input ref={fileRef} type="file" accept="image/*" className="hidden" onChange={(e) => { const f = e.target.files?.[0]; if (f) void onImportFile(f); e.currentTarget.value = "" }} />
        <Button variant="secondary" size="sm" disabled={importing} onClick={() => fileRef.current?.click()}>
          {importing ? "识别中…" : "上传展开图"}
        </Button>
        <Separator orientation="vertical" className="hidden h-6 sm:block" />
        <Button variant="aurora" size="sm" disabled={animating} onClick={() => void animate("fold")}>
          {animating ? "动画中…" : "折叠"}
        </Button>
        <Button variant="outline" size="sm" disabled={animating} onClick={() => void animate("unfold")}>
          展开
        </Button>
      </div>

      <div className="flex min-h-8 items-center gap-2 rounded-lg border border-border/60 bg-card/60 px-3 py-1.5 text-xs">
        <span className="font-bold text-foreground">
          {active ? elementLabel(net, active.type, active.id) : "hover / click 选择结构"}
        </span>
        <Separator orientation="vertical" className="h-4" />
        <span className="min-w-0 flex-1 truncate text-muted-foreground">
          {relationLines.length ? relationLines.join(" · ") : "选择面 / 边 / 点查看对应关系"}
        </span>
        {selection.selected && (
          <Badge variant="outline">已锁定</Badge>
        )}
      </div>

      <div className="grid gap-3 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <div className="rounded-xl border-2 border-shadow-ink bg-card/60 p-2">
          <PolyNetView
            net={net}
            selection={active}
            highlighted={highlighted}
            conflict={EMPTY_HL}
            onHover={(t, id) => selection.hover(t, id)}
            onSelect={(t, id) => selection.select(t, id)}
            onHoverLeave={() => selection.clearHover()}
          />
        </div>
        <div className="rounded-xl border-2 border-shadow-ink bg-card/60 p-2">
          {Object.keys(faces).length ? (
            <PolySolidView
              net={net}
              faces={faces}
              selection={active}
              focusSelection={selection.selected}
              highlighted={highlighted}
              conflict={EMPTY_HL}
              onHover={(t, id) => selection.hover(t, id)}
              onSelect={(t, id) => selection.select(t, id)}
              onHoverLeave={() => selection.clearHover()}
              onResetView={() => selection.clearAll()}
            />
          ) : (
            <p className="p-6 text-sm text-muted-foreground">立体计算中…</p>
          )}
        </div>
      </div>
    </div>
  )
}
