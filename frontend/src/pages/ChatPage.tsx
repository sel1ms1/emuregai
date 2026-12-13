import { ApiStatusCard } from "@/components/ApiStatusCard"

export function ChatPage() {
  return (
    <section className="space-y-4">
      <div>
        <h1 className="text-2xl font-semibold">System status</h1>
        <p className="text-muted-foreground">
          Connection between the interface, the API, the RAG prototype and
          Ollama.
        </p>
      </div>
      <ApiStatusCard />
    </section>
  )
}
