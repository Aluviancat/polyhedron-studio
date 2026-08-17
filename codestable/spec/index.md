# Project Spec

## 这个项目是什么

多面体展开图训练工具。一个独立的多面体平面展开 ↔ 立体空间训练与题目讲解工具：
Python 几何核心 + FastAPI 薄路由 + React Web 前端，把折纸盒题的面、边、点折叠对应
关系变成可操作、可动画、可标注、可由 AI 查询和解释的显式空间关系。

服务唯一用户——一个练习图形推理折纸盒/展开图题的学习者。

## 能力地图

- **多面体展开↔立体训练**：Web 专项工具把折纸盒题的面、边、点折叠对应关系变成可操作、
  可动画、可标注、可由 AI 查询解释的显式空间关系；范围限正方体/立方体与四面体

## 使用路径

- 想理解系统能做什么（需求层）：读 `codestable/spec/requirements/index.md`
- 想理解多面体展开↔立体训练的稳定能力：读 `codestable/spec/requirements/polyhedron-net-trainer.md`
- 想理解这条变更线的设计取舍与执行证据：读 `codestable/epics/005-o-多面体展开图训练工具/spec.md`
- 想看已关闭 issue 历史：读 `codestable/epics/005-o-多面体展开图训练工具/issues/`

## 架构落点

- **几何核心**：`server/polyhedron/` 无 UI 依赖的拓扑、折叠、关系查询与判断包（含 `tests/`）
- **服务入口**：`server/polyhedron_api.py` 提供 `/api/polyhedron/*` FastAPI 薄路由，
  `server/main.py` 挂载；GUI 与 AI 共用 `service.py` 同一几何真相
- **Web 前端**：`web/src/pages/`（PolyhedronStudio / PolyhedronQuestion）+
  `web/src/features/polyhedron/` 双视图组件；React/TS/shadcn/Tailwind 骨架
- **数据层**：独立 SQLite（`data/polyhedron.db`），`polyhedron_documents` /
  `polyhedron_questions` 表由 `server/polyhedron/store.py` 建表管理

## 当前边界

- **做**：正方体/立方体（11 种网）与四面体（2 种网）展开图训练与题目讲解；印刷图片
  识别 + 人工校正草稿；GUI 与 AI 同一几何真相；PC Chrome、移动 Chromium/Safari 类
  现代浏览器
- **不做**：其他规则多面体、不规则多面体、通用 CAD/折纸系统、把题图当整张纹理贴模型、
  通用网页工作台
