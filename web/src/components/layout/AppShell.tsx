import { NavLink, Outlet } from "react-router-dom"
import { cn } from "@/lib/utils"

// 005 模块边界：本壳只暴露多面体训练入口；学习系统旧路由保持不动。
const NAV: { to: string; label: string; end?: boolean }[] = [
  { to: "/polyhedron/studio", label: "空间训练" },
  { to: "/polyhedron/question", label: "题目模式" },
]

function NavItems() {
  return (
    <>
      {NAV.map((item) => (
        <NavLink
          key={item.to}
          to={item.to}
          end={item.end}
          className={({ isActive }) =>
            cn(
              "block whitespace-nowrap rounded-lg px-3 py-2 text-sm font-medium transition-colors",
              isActive
                ? "bg-primary text-primary-foreground"
                : "text-muted-foreground hover:bg-muted hover:text-foreground",
            )
          }
        >
          {item.label}
        </NavLink>
      ))}
    </>
  )
}

export function AppShell() {
  return (
    <div className="min-h-screen bg-background text-foreground">
      {/* 窄屏顶部导航 */}
      <header className="sticky top-0 z-20 border-b-2 border-shadow-ink bg-card/95 px-4 py-2 backdrop-blur md:hidden">
        <div className="mb-1 flex items-center justify-between px-1">
          <div>
            <h1 className="text-sm font-bold tracking-tight">Polyhedron Studio</h1>
            <p className="text-xs text-muted-foreground">多面体空间训练</p>
          </div>
        </div>
        <nav className="flex gap-1 overflow-x-auto pb-1">
          <NavItems />
        </nav>
      </header>

      <div className="flex">
        {/* 桌面侧边栏 */}
        <aside className="sticky top-0 hidden h-screen w-56 shrink-0 border-r-2 border-shadow-ink bg-card p-4 md:block">
          <div className="mb-6 px-2">
            <h1 className="text-sm font-bold tracking-tight">Polyhedron Studio</h1>
            <p className="text-xs text-muted-foreground">多面体空间训练</p>
          </div>
          <nav className="space-y-1">
            <NavItems />
          </nav>
        </aside>

        {/* 主内容 */}
        <main className="min-w-0 flex-1 p-4 md:p-8">
          <div className="mx-auto max-w-6xl">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  )
}
