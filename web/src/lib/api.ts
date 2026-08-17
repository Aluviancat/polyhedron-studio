/**
 * API 封装层
 *
 * 所有请求走相对路径 /api，由 Vite dev server proxy 到 FastAPI (127.0.0.1:8000)。
 * 生产构建时需配反向代理或改 BASE_URL。
 */

const BASE = "/api"

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok || (data && data.error)) {
    throw new Error(data?.error || `HTTP ${res.status}`)
  }
  return data as T
}

/**
 * polyhedron 端点统一返回 { ok, data }。此 helper 解包 data；
 * 后端 error 时 request() 已经抛错。
 */
async function polyRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await request<{ ok?: boolean; data?: T }>(path, init)
  if (res && res.ok === false) throw new Error("polyhedron request failed")
  if (!res || !("data" in res)) throw new Error("polyhedron response missing data")
  return res.data as T
}


// ============================================================
// 多面体空间训练类型
// ============================================================

export interface PolyNetVertex {
  id: string
  x: number
  y: number
}

export interface PolyDecoration {
  kind: string
  payload: string
  label: string
  anchor: { kind: string; vertex?: string; edge?: string }
  rotation_deg: number
}

export interface PolyFace {
  id: string
  vertices: string[]
  decoration: PolyDecoration | null
  meta: Record<string, unknown>
}

export interface PolyNet {
  schema_version: number
  name: string
  vertices: PolyNetVertex[]
  faces: PolyFace[]
  edges: { id: string; a: string; b: string; face_ids: string[] }[]
}

export interface PolyCatalog {
  cube_nets: { id: string; name: string; net: PolyNet }[]
  tetra_nets: { id: string; name: string; net: PolyNet }[]
  sample_cube: { id: string; net: PolyNet }
  sample_tetra: { id: string; net: PolyNet }
}

export interface PolyKeyframe {
  t: number
  faces: Record<string, { vertices: [number, number, number][]; normal: [number, number, number] }>
}

export interface PolyRelation {
  element_type: string
  element_id: string
  [key: string]: unknown
}

export interface PolyConflict {
  type: string
  option_label: string
  stem_elements: string[]
  option_elements: string[]
  expected: unknown
  actual: unknown
  message: string
}

export interface PolyOptionResult {
  label: string
  matches_stem: boolean
  is_answer: boolean
  conflicts: PolyConflict[]
  first_conflict: PolyConflict | null
  common_labels: string[]
  space_vertex_map: Record<string, string>
  space_edge_map: Record<string, string>
}

export interface PolyCheckResult {
  direction: string
  ask: string
  results: PolyOptionResult[]
  answer_options: string[]
}

export interface PolyFigure {
  id: string
  kind: string
  net?: PolyNet
  panel?: { bbox: number[]; png_base64: string }
  source_bbox?: number[]
}

export interface PolyQuestion {
  id?: number
  title: string
  direction: string
  ask: string
  answer?: string | null
  stem: PolyFigure[]
  options: { label: string; figure: PolyFigure }[]
  explanation?: string
}

export interface PolyImportQuestionResult {
  document: PolyQuestion
  parse: PolyParseResult
  correction_required: boolean
  saved_question_id?: number
}

export interface PolyParseResult {
  net: PolyNet | null
  crops: {
    face_id: string
    bbox: number[]
    png_base64: string
    anchor_vertex_index: number
  }[]
  panels: { bbox: number[]; area_ratio: number; aspect: number }[]
  warnings: string[]
  source_size: number[]
}


// ============================================================
// API 方法
// ============================================================

export const api = {
  // ---- 多面体空间训练 ----
  polyCatalog: () => polyRequest<PolyCatalog>("/polyhedron/catalog"),

  polyFold: (model: PolyNet, frames = 24) =>
    polyRequest<Record<string, unknown> & { fold_keyframes?: PolyKeyframe[] }>(
      "/polyhedron/fold",
      { method: "POST", body: JSON.stringify({ model, frames }) },
    ),

  polyKeyframes: (model: PolyNet, direction: "fold" | "unfold" = "fold", frames = 24) =>
    polyRequest<{ frames: PolyKeyframe[] }>("/polyhedron/keyframes", {
      method: "POST",
      body: JSON.stringify({ model, direction, frames }),
    }),

  polyQuery: (model: PolyNet, elementType: string, elementId: string) =>
    polyRequest<PolyRelation>("/polyhedron/query", {
      method: "POST",
      body: JSON.stringify({ model, element_type: elementType, element_id: elementId }),
    }),

  polyCorrespond: (
    stemModel: PolyNet,
    optionModel: PolyNet,
    elementType: string,
    elementId: string,
  ) =>
    polyRequest<Record<string, unknown>>("/polyhedron/correspond", {
      method: "POST",
      body: JSON.stringify({
        stem_model: stemModel,
        option_model: optionModel,
        element_type: elementType,
        element_id: elementId,
      }),
    }),

  polyCheck: (document: PolyQuestion) =>
    polyRequest<PolyCheckResult>("/polyhedron/check", {
      method: "POST",
      body: JSON.stringify({ document }),
    }),

  polySamples: () => polyRequest<PolyQuestion[]>("/polyhedron/samples"),

  polyImport: (file: File, mode: "auto" | "cube" | "question" = "auto") => {
    const form = new FormData()
    form.append("file", file)
    form.append("mode", mode)
    form.append("save", "false")
    return fetch(`${BASE}/polyhedron/import`, { method: "POST", body: form })
      .then(async (r) => {
        const data = await r.json().catch(() => ({}))
        if (!r.ok || data?.error) throw new Error(data?.error || `HTTP ${r.status}`)
        return data as { ok: boolean; data: PolyParseResult; error?: string }
      })
  },

  polyImportQuestion: (file: File, title = "") => {
    const form = new FormData()
    form.append("file", file)
    form.append("title", title)
    form.append("direction", "net_to_solid")
    form.append("ask", "find_correct")
    form.append("save", "true")
    return fetch(`${BASE}/polyhedron/import-question`, { method: "POST", body: form })
      .then(async (r) => {
        const data = await r.json().catch(() => ({}))
        if (!r.ok || data?.error) throw new Error(data?.error || `HTTP ${r.status}`)
        return data as { ok: boolean; data: PolyImportQuestionResult; error?: string }
      })
  },

  polyDocuments: (kind?: string) =>
    polyRequest<{ id: number; kind: string; name: string; status: string }[]>(
      `/polyhedron/documents${kind ? `?kind=${encodeURIComponent(kind)}` : ""}`,
    ),

  polyDocument: (id: number) =>
    polyRequest<{ id: number; kind: string; model: PolyNet; status: string }>(
      `/polyhedron/documents/${id}`,
    ),

  polyQuestions: () =>
    polyRequest<{ id: number; title: string; status: string }[]>("/polyhedron/questions"),

  polyQuestion: (id: number) =>
    polyRequest<{ id: number; title: string; document: PolyQuestion; status: string }>(
      `/polyhedron/questions/${id}`,
    ),

  polyExplain: (questionId: number, option: string) =>
    polyRequest<Record<string, unknown>>(
      `/polyhedron/questions/${questionId}/explain?option=${encodeURIComponent(option)}`,
    ),
}
