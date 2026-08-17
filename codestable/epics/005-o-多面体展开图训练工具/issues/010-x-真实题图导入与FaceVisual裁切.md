---
kind: issue
title: "真实题图导入与 FaceVisual 裁切"
type: feature
status: closed
created: 2026-08-16
---

# 真实题图导入与 FaceVisual 裁切

## 做成以后是什么样

上传 P59–P63 的真实教材题图后，工具返回真实结构化草稿：题干/选项区域、可结构化
的展开图 Face/Edge/Vertex、逐 Face 原图裁切贴图与视觉面板兜底。2D 展开图和 3D 立体
使用同一份 Face + FaceVisual 数据；无法结构化的立体图明确标为“待校正”，不伪造结果。

**范围：** 题图分割、FaceVisual、真实草稿导入、几何验证、前端视觉面板。
**不包含：** 完整识别立体选项的隐藏面、SVG/Symbol 高置信自动重建。

## 执行记录

- 将题图识别最大边提升到 2000，P59–P63 视觉面板不降采样裁切。
- Face 裁切改为标准局部坐标：x=v0→v1、y=v0→v3，贴图随 Face 拓扑传播；
  原图贴图为默认 FaceVisual。
- `_build_cube_from_cells` / tetra 均先做拓扑验证（8 顶点/12 空间边/3 相对面对；
  四面体 4 顶点/6 空间边），不合法返回待校正，不强行生成“可折”假模型。
- `import_question_document` 改为真实草稿：优先用最大结构化网或左侧视觉面板作题干，
  选项来自真实检测网/未解析视觉面板，不再用 stem 生成假选项。
- 未解析面板以 data URI 保留，前端显示真实面板图片并标“待校正”。
- `service.validate_model` 与 `/api/polyhedron/validate` 提供统一几何验证。
- Face 关系查询增加 `local_sides` 与 `adjacent[{side, neighbor_side, edge_id}]`，
  可表达 Face A.RIGHT ↔ Face B.LEFT。
- 验证：后端 26 项测试全绿；P60/P59 真实面板在 Web 中显示 6 张真实 Face 贴图 /
  4 张选项视觉面板；无网络错误；`pnpm build` 通过、`pnpm lint` 0 error。

## 关闭时

- 回写 Epic spec：真实草稿导入链路、FaceVisual 局部坐标契约、几何验证门禁。
- 遗留：立体选项隐藏面重建与逐面板手势校正仍未实现。
