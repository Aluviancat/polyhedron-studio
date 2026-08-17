# Polyhedron Studio

把图形推理中的“折纸盒”从静态答案，变成可以观察、折叠、旋转、标注和判题的空间训练工具。

Polyhedron Studio 使用同一套几何模型连接平面展开图与三维多面体，让面、边、点的对应关系可视、可查，也可以交给程序或 AI 作出一致解释。目前支持正方体的 11 种展开网和四面体的 2 种展开网。

![Polyhedron Studio 空间训练界面](docs/images/polyhedron-studio.png)

## 核心能力

- **空间训练**：平面展开图与立体视口并排联动，支持折叠/展开动画、旋转、平移以及面、边、点选择。
- **目录网浏览**：内置 11 种正方体网和 2 种四面体网，可快速切换并观察折叠结果。
- **印刷图导入**：上传展开图照片后使用 OpenCV 在本地识别轮廓和直线，生成可人工校正的结构草稿。
- **题目模式**：支持展开→立体、立体→展开、展开↔展开、立体↔立体四类判断方向，并给出结构化冲突讲解。
- **统一几何真相**：Web 界面、命令行、API 和 AI 查询共同使用 Python 几何核心，避免各自实现一套判断逻辑。
- **本地优先**：识别、题目数据和图片均保存在本地，不依赖 OCR 大模型或云服务。

## 当前范围

项目专注于图形推理中的多面体展开与折叠训练：

- 支持正方体/立方体与四面体。
- 支持印刷展开图识别、人工校正、空间关系查询和题目讲解。
- 暂不处理其他规则多面体、不规则多面体、通用 CAD 或通用折纸设计。

## 技术栈

| 层次 | 技术 |
| --- | --- |
| 几何核心 | Python、NumPy、OpenCV |
| API | FastAPI、Uvicorn、SQLite |
| Web | React 19、TypeScript、Vite、Tailwind CSS |
| 质量检查 | pytest、TypeScript、Oxlint |

## 快速开始

### 环境要求

- Python 3.12+
- Node.js 20+
- pnpm 9+

### 安装依赖

```bash
# 后端
cd server
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# 前端
cd ../web
pnpm install
```

### 启动开发环境

分别打开两个终端：

```bash
# 终端 1：FastAPI，默认端口 8000
cd server
.venv/bin/uvicorn main:app --port 8000
```

```bash
# 终端 2：Vite，默认端口 5173
cd web
pnpm dev
```

打开 <http://127.0.0.1:5173>。API 文档位于 <http://127.0.0.1:8000/docs>。

如果后端不在 8000 端口，可为前端代理指定地址：

```bash
POLY_API_ORIGIN=http://127.0.0.1:8010 pnpm dev
```

## 构建与测试

```bash
# 前端类型检查与生产构建
cd web && pnpm build

# 前端静态检查
cd web && pnpm lint

# 后端几何核心与 API 测试
cd server && .venv/bin/python -m pytest polyhedron/tests/ -q
```

少数回归测试会引用外部真题图片；文件不存在时自动跳过，不影响其余测试。

## 数据与隐私

- SQLite 数据库：`data/polyhedron.db`
- 上传图片：`data/images/polyhedron/`
- 可用 `POLYHEDRON_DB_PATH` 和 `POLYHEDRON_IMAGES_DIR` 覆盖默认位置。
- 数据库、上传图片、虚拟环境、依赖目录和本地配置均已从 Git 排除。

## 目录结构

```text
polyhedron-studio/
├── server/
│   ├── main.py                 # FastAPI 入口
│   ├── polyhedron_api.py       # /api/polyhedron/* 路由
│   └── polyhedron/             # 拓扑、折叠、识别、判题与持久化核心
├── web/
│   └── src/
│       ├── features/polyhedron/ # 平面网与立体视图
│       ├── pages/               # 空间训练与题目模式
│       └── lib/api.ts           # 类型化 API 客户端
├── data/                        # 本地运行时数据，不纳入 Git
├── docs/images/                 # README 等公开文档图片
└── codestable/                  # 愿景、规格、演化记录与设计依据
```

## 设计资料

- 当前能力与边界：`codestable/spec/index.md`
- 产品愿景：`codestable/vision/index.md`
- 需求契约：`codestable/spec/requirements/polyhedron-net-trainer.md`
- 演化史与设计取舍：`codestable/epics/005-o-多面体展开图训练工具/`
- 折叠手性与贴图约定：`codestable/notes/024-多面体折叠手性与贴图钉图约定.md`
