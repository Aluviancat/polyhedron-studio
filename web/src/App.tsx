import { createBrowserRouter, Navigate, RouterProvider } from "react-router-dom"
import { AppShell } from "@/components/layout/AppShell"
import { PolyhedronStudioPage } from "@/pages/PolyhedronStudio"
import { PolyhedronQuestionPage } from "@/pages/PolyhedronQuestion"

const router = createBrowserRouter([
  {
    element: <AppShell />,
    children: [
      { path: "/", element: <Navigate to="/polyhedron/studio" replace /> },
      { path: "/polyhedron/studio", element: <PolyhedronStudioPage /> },
      { path: "/polyhedron/question", element: <PolyhedronQuestionPage /> },
      { path: "/polyhedron/question/:id", element: <PolyhedronQuestionPage /> },
    ],
  },
])

function App() {
  return <RouterProvider router={router} />
}

export default App
