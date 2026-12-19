import { StrictMode } from "react"
import { createRoot } from "react-dom/client"
import { createBrowserRouter, RouterProvider } from "react-router"

import { Layout } from "@/components/Layout"
import { AdminPage } from "@/pages/AdminPage"
import { ChatPage } from "@/pages/ChatPage"
import { PortalPage } from "@/pages/PortalPage"
import "./index.css"

const router = createBrowserRouter([
  // The student portal with the embedded Regulation Assistant.
  { path: "/", element: <PortalPage /> },
  {
    element: <Layout />,
    children: [
      { path: "status", element: <ChatPage /> },
      { path: "admin", element: <AdminPage /> },
    ],
  },
])

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <RouterProvider router={router} />
  </StrictMode>
)
