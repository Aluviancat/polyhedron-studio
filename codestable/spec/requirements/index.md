# Requirements

## 这一层是什么

项目的"能力清单"——每份描述一个能力因什么问题而产生、怎么解决、边界在哪。需求文档讲"为什么要有"，架构文档讲"怎么搭"。

## 它负责什么

- 定义系统能力的用户故事、痛点和边界
- 为 feature design 和 epic 提供对齐基准

## 它不负责什么

- 技术实现方案（在 architecture 和 feature design 里）
- 排期和拆分计划（在 epic plan 里）

## 结构落点

| Slug | Status | Pitch |
|------|--------|-------|
| `polyhedron-net-trainer` | current | 把折纸盒题的面/边/点折叠对应变成可操作、可动画、可标注、可由 AI 查询解释的显式空间关系 |

## 关键考量

- req 只回答"要什么、为什么"，不回答"怎么分步实现"
- req 的 status 字段区分时间深度：current（正在满足）、draft（未来愿景）、outdated（已退役）
