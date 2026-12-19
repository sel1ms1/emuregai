import { NavLink, Outlet } from "react-router"

import { cn } from "@/lib/utils"

const links = [
  { to: "/", label: "Portal", end: true },
  { to: "/status", label: "Status", end: false },
  { to: "/admin", label: "Admin", end: false },
]

export function Layout() {
  return (
    <div className="min-h-svh">
      <header className="border-b">
        <nav className="mx-auto flex max-w-5xl items-center gap-6 px-4 py-3">
          <span className="font-semibold">EMURegAI</span>
          {links.map((link) => (
            <NavLink
              key={link.to}
              to={link.to}
              end={link.end}
              className={({ isActive }) =>
                cn(
                  "text-sm text-muted-foreground hover:text-foreground",
                  isActive && "text-foreground font-medium"
                )
              }
            >
              {link.label}
            </NavLink>
          ))}
        </nav>
      </header>
      <main className="mx-auto max-w-5xl px-4 py-6">
        <Outlet />
      </main>
    </div>
  )
}
