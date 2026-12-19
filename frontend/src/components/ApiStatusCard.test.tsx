import { render, screen } from "@testing-library/react"
import { afterEach, expect, test, vi } from "vitest"

import { ApiStatusCard } from "./ApiStatusCard"

afterEach(() => {
  vi.unstubAllGlobals()
})

function mockFetch(response: Response) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => response)
  )
}

test("shows the knowledge-base size from /api/status", async () => {
  mockFetch(
    Response.json({
      ollama_connected: true,
      default_model: "qwen3:4b-instruct",
      models: ["qwen3:4b-instruct"],
      index_ready: true,
      passages: 1334,
      embedding_windows: 1611,
      reviewed_documents: 0,
    })
  )
  render(<ApiStatusCard />)
  expect(await screen.findByText(/1334 passages/)).toBeInTheDocument()
  expect(screen.getByText("Ollama: connected")).toBeInTheDocument()
})

test("offers a retry when the API is unreachable", async () => {
  mockFetch(new Response("", { status: 502 }))
  render(<ApiStatusCard />)
  expect(await screen.findByText(/HTTP 502/)).toBeInTheDocument()
  expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument()
})
