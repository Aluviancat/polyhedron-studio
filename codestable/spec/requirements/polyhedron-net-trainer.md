# 多面体展开↔立体空间训练工具

## 这一能力解决什么问题

图形推理中的折纸盒/展开图题依赖“哪些面相对、哪些点重合、哪些边重合、图案旋转后方向
是否一致”。纸面只能看到两个静态端点，学习者必须在脑中完成折叠对应。该能力把这段
脑内想象变成可操作、可动画、可追踪、可标注、可由 AI 查询和解释的显式空间关系。

## 用户故事

- 学习者在 `/polyhedron/studio` 选择正方体 11 种或四面体 2 种展开图之一，或上传印刷
  展开图；选择任一面/边/顶点，连续折叠到立体，再展开回平面。
- 面高亮时同时标出相对面；顶点高亮时标出折叠后重合的平面顶点与该空间顶点连接的所有
  面；边高亮时标出重合平面边与该空间边相邻的面。
- 在 `/polyhedron/question` 打开题干 + A/B/C/D 题目，支持展开图↔立体四种方向与找
  正确项/找错误项。正确项跨图同步高亮；错误项先标可对应结构，再标首个空间冲突及原因。

## 当前范围与边界

- **做**：正方体/立方体（11 种网）与四面体（2 种网）；印刷图片识别 + 人工校正草稿；
  GUI 与 AI 同一几何真相；PC Chrome、移动 Chromium/Safari 类现代浏览器。
- **不做**：其他规则多面体、不规则多面体、通用 CAD/折纸系统、把题图当整张纹理贴模型。
- **识别边界**：自动识别结果始终是 `draft`；识别不完整返回 warnings 与面板，不得伪造
  完整结构。真实题目中立体选项的隐藏面仍需人工校正。
- **模块边界**：Web 壳只暴露空间训练与题目模式入口。

## 稳定契约

- 结构化展开图：面、公共边、顶点、方向性图案及其相对边/顶点的锚点组成 Net JSON。
  Net 坐标统一为 y-up（与目录图谱一致）；图片检测的 y-down 坐标必须在写入
  `face_defs` 前换算，导入网与逐面纹理不得相对原图镜像。
- FaceVisual：`Raster | SVG | Symbol`；原图逐 Face 裁切是默认路径，同一网的每个
  Face 必须写入自己的裁片 payload，不允许把循环末值复制到所有面。Face 局部坐标
  固定为 x=v0→v1、y=v0→v3，折叠只变换 Face，不重新猜测图案方向。
- 有向邻接：公共边记录两侧 side，可表达 `A.RIGHT ↔ B.LEFT`。
- 导入门禁：真实题图先分割面板，再检测 Face/Edge/Vertex/Adjacency；合法立方体必须
  6 面、12 空间边、8 空间顶点；合法四面体必须 4 面、6 空间边、4 空间顶点。不合法
  或未解析内容标“待校正”，不生成假立体。
- 显示契约：图形层默认渲染面的 SVG/raster 图案；faceId 只作内部身份，不直接显示在题面上。
  层序固定为“全部面填充与裁切纹理 → 被遮挡面 multiply ghost → 普通面/边/
  点标注 → 显著面/边/点标注”；立体贴图按深度使用约 0.32–0.86 的透视能见度，
  被遮挡面更弱但印刷内容可隐约透出；显著点面边标注带背景 halo，面高亮为
  半透明填充，贴图不得覆盖结构可视化标注，标注也不得遮蔽贴图。
- 选择契约：active = click selection ?? hover；click 同元素取消、新元素转移；有 click
  selection 时 hover 不覆盖；展开图与立体图共享状态。
- 折叠结果：空间顶点等价类、空间边等价类、相对面、相邻面由同一 `polyhedron.service`
  计算；GUI 与 AI 不允许各自复制判断逻辑。印刷图导入的 Net 以
  `fold_frame=image` 标记，折叠前仅对几何做 y 反射（ID 不变），保证立体
  与平面网都跟随原图方向而不是互为镜像。
- 七类冲突：`opposite_face_violation`、`vertex_class_mismatch`、
  `vertex_incident_faces_mismatch`、`edge_pair_mismatch`、
  `edge_adjacent_faces_mismatch`、`face_pattern_orientation_mismatch`、
  `unmappable_structure`；每个冲突含题干/选项元素 ID、期望、实际与解释。
- 接口：FastAPI `/api/polyhedron/*` 与 `python -m polyhedron` 都只做
  `service.py` 的薄适配；统一返回 `{ok, data}` / `{ok: false, error, detail}`。
- 交互契约：hover 不动立体视口；click 后按“模型中心 → 选中结构”外向向量转向，
  并额外右旋约 30°（沿用 `yaw -= dx` 的右拖方向），保持约 30° 倾斜观察角；
  旋转输入统一为 `yaw -= dx`、
  `pitch += dy` 并提供双轴反向；PC 中键旋转/左键平移，移动端单指旋转/双指平移、
  点按选择；PC 左键平移灵敏度 1.35×、移动端双指平移 1.1×；
  复位恢复立方体/四面体各自默认视角；pan 不改变模型视觉尺寸；
  Fold/Unfold 动画结束后保持终点状态；展开图面保持 1:1。

## 证据入口

- 代码：`server/polyhedron/`、`server/polyhedron_api.py`、
  `web/src/features/polyhedron/`。
- 测试：`server/polyhedron/tests/`（core/parse/real crops/api）。
- 设计与过程：`codestable/epics/005-o-多面体展开图训练工具/spec.md`。
- 数据：`polyhedron_documents`、`polyhedron_questions` 位于独立 SQLite（`data/polyhedron.db`）。
