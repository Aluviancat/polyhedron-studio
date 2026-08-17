import { useEffect, useMemo, useRef, useState } from "react"
import { useNavigate, useParams } from "react-router-dom"
import { api, type PolyCheckResult, type PolyConflict, type PolyNet, type PolyOptionResult, type PolyQuestion, type PolyRelation } from "@/lib/api"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { PolyNetView, type Selection } from "@/features/polyhedron/PolyNetView"
import { PolySolidView } from "@/features/polyhedron/PolySolidView"
import { useFoldedNet } from "@/features/polyhedron/useFoldedNet"
import { usePolySelection } from "@/features/polyhedron/usePolySelection"
import { elementLabel, relationText, type ElementKind } from "@/features/polyhedron/geometry"

const DIRECTION_TEXT: Record<string, string> = {
  net_to_solid: "展开图 → 立体",
  solid_to_net: "立体 → 展开图",
  net_to_net: "展开图 ↔ 展开图",
  solid_to_solid: "立体 ↔ 立体",
}

function emptyHl() {
  return { faces: new Set<string>(), edges: new Set<string>(), vertices: new Set<string>() }
}

interface FigureProps {
  net: PolyNet | null
  panel?: { bbox: number[]; png_base64: string }
  renderKind: "net" | "solid"
  selection: Selection | null
  focusSelection?: Selection | null
  highlighted: { faces: Set<string>; edges: Set<string>; vertices: Set<string> }
  conflict: { faces: Set<string>; edges: Set<string>; vertices: Set<string> }
  onHover: (type: ElementKind, id: string) => void
  onSelect: (type: ElementKind, id: string) => void
  onHoverLeave?: () => void
  onResetView?: () => void
}

function QuestionFigure({ net, panel, renderKind, selection, focusSelection = null, highlighted, conflict, onHover, onSelect, onHoverLeave, onResetView }: FigureProps) {
  const { faces } = useFoldedNet(net)
  if (!net) {
    return panel?.png_base64 ? (
      <img src={panel.png_base64} alt="待校正的题目图形" className="h-auto w-full rounded-lg border-2 border-dashed border-warning/60 bg-card object-contain" />
    ) : (
      <div className="flex h-40 items-center justify-center rounded-lg border-2 border-dashed border-warning/60 text-xs text-muted-foreground">
        待校正图形
      </div>
    )
  }
  if (renderKind === "solid" && Object.keys(faces).length) {
    return <PolySolidView net={net} faces={faces} selection={selection} focusSelection={focusSelection} highlighted={highlighted} conflict={conflict} onHover={onHover} onSelect={onSelect} onHoverLeave={onHoverLeave} onResetView={onResetView} compact showControls={false} />
  }
  return <PolyNetView net={net} selection={selection} highlighted={highlighted} conflict={conflict} onHover={onHover} onSelect={onSelect} onHoverLeave={onHoverLeave} compact />
}

function relationHighlight(relation: PolyRelation | null, selection: Selection | null) {
  if (!relation || !selection) return emptyHl()
  const faces = new Set<string>()
  const edges = new Set<string>()
  const vertices = new Set<string>()
  if (selection.type === "face") {
    faces.add(selection.id)
    for (const f of (relation.opposite_faces as string[]) ?? []) faces.add(f)
  } else if (selection.type === "vertex") {
    vertices.add(selection.id)
    for (const v of (relation.merged_net_vertices as string[]) ?? []) vertices.add(v)
    for (const f of (relation.incident_faces as string[]) ?? []) faces.add(f)
  } else if (selection.type === "edge") {
    edges.add(selection.id)
    for (const e of (relation.merged_net_edges as string[]) ?? []) edges.add(e)
    for (const f of (relation.adjacent_faces as string[]) ?? []) faces.add(f)
  }
  return { faces, edges, vertices }
}

function focusKeys(relation: PolyRelation | null, selection: Selection | null): Set<string> {
  if (!relation || !selection) return new Set()
  const keys = new Set<string>([selection.id])
  if (selection.type === "face") {
    for (const f of (relation.opposite_faces as string[]) ?? []) keys.add(f)
    for (const f of (relation.adjacent_faces as string[]) ?? []) keys.add(f)
  } else if (selection.type === "vertex") {
    for (const v of (relation.merged_net_vertices as string[]) ?? []) keys.add(v)
    for (const f of (relation.incident_faces as string[]) ?? []) keys.add(f)
    if (relation.space_vertex_id) keys.add(String(relation.space_vertex_id))
  } else if (selection.type === "edge") {
    for (const e of (relation.merged_net_edges as string[]) ?? []) keys.add(e)
    for (const f of (relation.adjacent_faces as string[]) ?? []) keys.add(f)
    if (relation.space_edge_id) keys.add(String(relation.space_edge_id))
  }
  return keys
}

function focusedConflicts(result: PolyOptionResult | undefined, relation: PolyRelation | null, selection: Selection | null): PolyConflict[] {
  if (!result || !selection || !relation) return []
  const keys = focusKeys(relation, selection)
  return result.conflicts.filter((c) => c.stem_elements.some((x) => keys.has(x)) || c.option_elements.some((x) => keys.has(x)))
}

function focusedSets(
  conflicts: PolyConflict[],
  side: "stem" | "option",
) {
  const faces = new Set<string>()
  const edges = new Set<string>()
  const vertices = new Set<string>()
  for (const c of conflicts) {
    const elements = side === "stem" ? c.stem_elements : c.option_elements
    for (const x of elements) {
      if (x.startsWith("F")) faces.add(x)
      else if (x.startsWith("E")) edges.add(x)
      else if (x.startsWith("V") || x.startsWith("S")) vertices.add(x)
    }
  }
  return { faces, edges, vertices }
}

export function PolyhedronQuestionPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [samples, setSamples] = useState<PolyQuestion[]>([])
  const [saved, setSaved] = useState<{ id: number; title: string; status: string }[]>([])
  const [doc, setDoc] = useState<PolyQuestion | null>(null)
  const [check, setCheck] = useState<PolyCheckResult | null>(null)
  const [selectedOption, setSelectedOption] = useState("")
  const [stemRelation, setStemRelation] = useState<PolyRelation | null>(null)
  const [optionRelation, setOptionRelation] = useState<PolyRelation | null>(null)
  const [optionElementIds, setOptionElementIds] = useState<string[]>([])
  const [error, setError] = useState<string | null>(null)
  const [importing, setImporting] = useState(false)
  const [importNote, setImportNote] = useState<string | null>(null)
  const questionFileRef = useRef<HTMLInputElement>(null)
  const selection = usePolySelection()
  const active = selection.active

  useEffect(() => {
    api.polySamples().then(setSamples).catch((e) => setError(String(e)))
    api.polyQuestions().then(setSaved).catch(() => setSaved([]))
  }, [])

  useEffect(() => {
    if (!id) {
      setDoc(null)
      return
    }
    api
      .polyQuestion(Number(id))
      .then((row) => {
        setDoc(row.document)
        setSelectedOption("")
        setCheck(null)
        selection.clearAll()
      })
      .catch((e) => setError(String(e)))
  }, [id])

  async function openDoc(next: PolyQuestion) {
    setDoc(next)
    setSelectedOption("")
    setCheck(null)
    setError(null)
    selection.clearAll()
  }

  async function onImportQuestion(file: File) {
    setImporting(true)
    setError(null)
    setImportNote(null)
    try {
      const res = await api.polyImportQuestion(file)
      if (!res.ok) throw new Error(res.error || "题目导入失败")
      const result = res.data
      setImportNote(
        result.saved_question_id
          ? `已保存为题目 #${result.saved_question_id}；题干网自动识别，选项待校正。`
          : "题干网自动识别完成；选项待校正。",
      )
      openDoc(result.document)
    } catch (e) {
      setError(String(e))
    } finally {
      setImporting(false)
    }
  }

  useEffect(() => {
    let cancelled = false
    setStemRelation(null)
    setOptionRelation(null)
    setOptionElementIds([])
    if (!doc || !active) return
    const stem = doc.stem[0]
    const stemNet = stem?.net
    const option = doc.options.find((o) => o.label === selectedOption)
    if (!stemNet) return
    api
      .polyQuery(stemNet, active.type, active.id)
      .then(async (rel) => {
        if (cancelled) return
        setStemRelation(rel)
        if (!option?.figure.net) return
        const corr = await api.polyCorrespond(stemNet, option.figure.net, active.type, active.id)
        if (cancelled) return
        const ids = Array.isArray(corr.option_elements) ? (corr.option_elements as string[]) : []
        setOptionElementIds(ids)
        if (ids.length) {
          const orel = await api.polyQuery(option.figure.net, active.type, ids[0])
          if (!cancelled) setOptionRelation(orel)
        }
      })
      .catch(() => { if (!cancelled) setStemRelation(null) })
    return () => { cancelled = true }
  }, [doc, active, selectedOption])

  async function selectOption(label: string) {
    if (!doc) return
    setSelectedOption(label)
    selection.clearAll()
    const option = doc.options.find((o) => o.label === label)
    if (!doc.stem[0]?.net || !option?.figure.net) {
      setCheck(null)
      return
    }
    try {
      const result = await api.polyCheck(doc)
      setCheck(result)
    } catch (e) {
      setError(String(e))
    }
  }

  async function pickOption(type: ElementKind, elementId: string) {
    if (!doc) return
    const stem = doc.stem[0]
    const option = doc.options.find((o) => o.label === selectedOption)
    if (!option?.figure.net || !stem?.net) return
    try {
      const corr = await api.polyCorrespond(option.figure.net, stem.net, type, elementId)
      const ids = Array.isArray(corr.option_elements) ? (corr.option_elements as string[]) : []
      const target = ids[0] ?? elementId
      selection.select(type, target)
    } catch {
      selection.select(type, elementId)
    }
  }

  const optionResult = useMemo(
    () => check?.results.find((r) => r.label === selectedOption),
    [check, selectedOption],
  )

  const stemHl = useMemo(() => relationHighlight(stemRelation, active), [stemRelation, active])
  const optionHl = useMemo(() => relationHighlight(optionRelation, active), [optionRelation, active])
  const optionSelection: Selection | null = active && optionElementIds.length ? { type: active.type, id: optionElementIds[0] } : null
  const activeConflicts = useMemo(() => focusedConflicts(optionResult, stemRelation, active), [optionResult, stemRelation, active])
  const stemConflict = useMemo(() => focusedSets(activeConflicts, "stem"), [activeConflicts])
  const optionConflict = useMemo(() => focusedSets(activeConflicts, "option"), [activeConflicts])

  const stem = doc?.stem[0]
  const solidOptions = doc?.direction === "net_to_solid" || doc?.direction === "solid_to_solid"

  if (!id && !doc) {
    return (
      <div className="space-y-4">
        <header className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-xl font-bold">题目模式</h2>
          <input ref={questionFileRef} type="file" accept="image/*" className="hidden" onChange={(e) => { const f = e.target.files?.[0]; if (f) void onImportQuestion(f); e.currentTarget.value = "" }} />
          <Button variant="secondary" size="sm" disabled={importing} onClick={() => questionFileRef.current?.click()}>
            {importing ? "识别中…" : "导入题目图片"}
          </Button>
        </header>
        {error && <Alert variant="error" className="py-2"><AlertDescription>{error}</AlertDescription></Alert>}
        {importNote && <p className="text-xs text-muted-foreground">{importNote}</p>}

        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {samples.map((q, i) => (
            <button key={i} type="button" className="rounded-xl border-2 border-shadow-ink bg-card p-3 text-left transition-transform hover:-translate-y-px" onClick={() => openDoc(q)}>
              <p className="text-sm font-bold">{q.title}</p>
              <p className="mt-1 text-xs text-muted-foreground">{DIRECTION_TEXT[q.direction]} · {q.ask === "find_correct" ? "找正确项" : "找错误项"}</p>
            </button>
          ))}
        </div>

        {saved.length > 0 && (
          <div className="space-y-2">
            {saved.map((q) => (
              <Button key={q.id} variant="outline" className="w-full justify-start" onClick={() => navigate(`/polyhedron/question/${q.id}`)}>
                {q.id} · {q.title} · {q.status}
              </Button>
            ))}
          </div>
        )}
      </div>
    )
  }

  if (!doc || !stem) {
    return <div className="p-8 text-sm text-muted-foreground">题目加载中或不存在。</div>
  }

  const relationLines = relationText(stemRelation, active?.type ?? "face")

  return (
    <div className="space-y-3">
      <header className="flex flex-wrap items-center justify-between gap-2">
        <div className="min-w-0">
          <h2 className="truncate text-xl font-bold">{doc.title}</h2>
          <p className="text-xs text-muted-foreground">
            {DIRECTION_TEXT[doc.direction]} · {doc.ask === "find_correct" ? "找正确项" : "找错误项"}
            {stem.kind === "visual" && <span className="ml-2 font-bold text-warning">题干为待校正视觉图</span>}
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={() => navigate("/polyhedron/question")}>返回</Button>
      </header>

      {error && <Alert variant="error" className="py-2"><AlertDescription>{error}</AlertDescription></Alert>}

      <div className="flex min-h-8 items-center gap-2 rounded-lg border border-border/60 bg-card/60 px-3 py-1.5 text-xs">
        <span className="font-bold">
          {active && stem.net ? elementLabel(stem.net, active.type, active.id) : "hover / click 选择结构"}
        </span>
        <span className="min-w-0 flex-1 truncate text-muted-foreground">
          {relationLines.length ? relationLines.join(" · ") : "选择结构后显示对应关系与错误条件"}
        </span>
        {selection.selected && <Badge variant="outline">已锁定</Badge>}
      </div>

      <div className="grid gap-3 lg:grid-cols-2">
        <div className="min-w-0 space-y-3">
          {doc.stem.map((fig) => (
            <div key={fig.id} className="rounded-xl border-2 border-shadow-ink bg-card/60 p-2">
              <QuestionFigure
                net={fig.net ?? null}
                panel={fig.panel}
                renderKind={doc.direction === "solid_to_net" || doc.direction === "solid_to_solid" ? "solid" : "net"}
                selection={active}
                focusSelection={selection.selected}
                highlighted={stemHl}
                conflict={stemConflict}
                onHover={(t, eid) => selection.hover(t, eid)}
                onSelect={(t, eid) => selection.select(t, eid)}
                onHoverLeave={() => selection.clearHover()}
                onResetView={() => selection.clearAll()}
              />
            </div>
          ))}
        </div>

        <div className="min-w-0">
          <div className="mb-1 flex items-center justify-between text-xs font-bold uppercase tracking-wide text-muted-foreground">
            <span>选项</span>
            <span>{selectedOption ? `已选 ${selectedOption}` : ""}</span>
          </div>
          <div className="grid grid-cols-2 gap-2">
            {doc.options.map((opt) => {
              const res = check?.results.find((r) => r.label === opt.label)
              const activeOption = selectedOption === opt.label
              const conflict = activeOption ? optionConflict : emptyHl()
              return (
                <div
                  key={opt.label}
                  role="button"
                  tabIndex={0}
                  onClick={() => void selectOption(opt.label)}
                  onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); void selectOption(opt.label) } }}
                  className={`rounded-xl border-2 p-1.5 text-left transition-transform hover:-translate-y-px ${activeOption ? "border-ring bg-card" : "border-shadow-ink bg-card/60"}`}
                >
                  <div className="mb-1 flex items-center justify-between px-1">
                    <span className="text-sm font-bold">{opt.label}</span>
                    {opt.figure.kind === "visual" && <Badge variant="outline">待校正</Badge>}
                    {res && (
                      <Badge variant={res.matches_stem ? "default" : "destructive"}>
                        {res.matches_stem ? "对应" : "冲突"}
                      </Badge>
                    )}
                  </div>
                  <QuestionFigure
                    net={opt.figure.net ?? null}
                    panel={opt.figure.panel}
                    renderKind={solidOptions ? "solid" : "net"}
                    selection={activeOption ? optionSelection : null}
                    focusSelection={activeOption ? optionSelection : null}
                    highlighted={activeOption ? optionHl : emptyHl()}
                    conflict={conflict}
                    onHover={(t, eid) => { if (activeOption) void pickOption(t, eid) }}
                    onSelect={(t, eid) => { if (activeOption) void pickOption(t, eid) }}
                  />
                </div>
              )
            })}
          </div>
        </div>
      </div>

      {activeConflicts.length > 0 && (
        <div className="rounded-xl border-2 border-destructive/60 bg-destructive/10 p-2 text-sm text-destructive">
          <p className="font-bold">当前结构冲突</p>
          {activeConflicts.slice(0, 3).map((c, i) => (
            <p key={`${c.type}-${i}`} className="mt-1">{c.message}</p>
          ))}
          {optionResult?.first_conflict && (
            <p className="mt-1 font-bold">首个冲突：{optionResult.first_conflict.message}</p>
          )}
        </div>
      )}
    </div>
  )
}
