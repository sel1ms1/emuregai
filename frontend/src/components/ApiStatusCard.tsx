import { useEffect, useState } from "react"

import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { getStatus, type ApiStatus } from "@/lib/api"

type State =
  | { kind: "loading" }
  | { kind: "error"; message: string }
  | { kind: "ready"; status: ApiStatus }

export function ApiStatusCard() {
  const [state, setState] = useState<State>({ kind: "loading" })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    getStatus(controller.signal)
      .then((status) => setState({ kind: "ready", status }))
      .catch((error: unknown) => {
        if (controller.signal.aborted) return
        const message = error instanceof Error ? error.message : String(error)
        setState({ kind: "error", message })
      })
    return () => controller.abort()
  }, [attempt])

  function retry() {
    setState({ kind: "loading" })
    setAttempt((n) => n + 1)
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Backend connection</CardTitle>
        <CardDescription>
          React → FastAPI → RAG prototype → Ollama
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-3 text-sm">
        {state.kind === "loading" && <p>Checking the API…</p>}
        {state.kind === "error" && (
          <>
            <p className="text-destructive">{state.message}</p>
            <p className="text-muted-foreground">
              Is the backend running on port 8000?
            </p>
            <Button variant="outline" onClick={retry}>
              Retry
            </Button>
          </>
        )}
        {state.kind === "ready" && (
          <ul className="space-y-1">
            <li>API: reachable</li>
            <li>
              Ollama:{" "}
              {state.status.ollama_connected ? "connected" : "not connected"}
            </li>
            <li>Default model: {state.status.default_model}</li>
            <li>
              Knowledge base: {state.status.passages} passages,{" "}
              {state.status.embedding_windows} embedding windows
            </li>
            <li>Reviewed documents: {state.status.reviewed_documents}</li>
          </ul>
        )}
      </CardContent>
    </Card>
  )
}
