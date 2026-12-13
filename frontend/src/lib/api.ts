// Mirrors StatusResponse in backend/app/main.py.
export type ApiStatus = {
  ollama_connected: boolean
  default_model: string
  models: string[]
  index_ready: boolean
  passages: number
  embedding_windows: number
  reviewed_documents: number
}

export type StudentProfile = {
  programme: string
  department: string
  entry_year: string
}

export type HistoryItem = { role: "user" | "assistant"; content: string }

// One quoted source passage, as returned by the RAG prototype.
export type Passage = {
  unit_id: string
  quote: string
  excerpts?: string[]
  document_title: string
  source_url: string
  source_fragment?: string
  source_heading?: string
  source_verified?: boolean
}

export type AskResponse = {
  status: string
  message?: string
  results?: Passage[]
  citations?: Passage[]
  clarification?: string
}

export async function getStatus(signal?: AbortSignal): Promise<ApiStatus> {
  const response = await fetch("/api/status", { signal })
  if (!response.ok) {
    throw new Error(`Status request failed (HTTP ${response.status})`)
  }
  return response.json()
}

export async function askQuestion(
  question: string,
  profile: StudentProfile,
  history: HistoryItem[]
): Promise<AskResponse> {
  const response = await fetch("/api/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, profile, history, preview: true }),
  })
  const data = (await response.json().catch(() => ({}))) as Partial<AskResponse>
  // Refusals and SERVICE_UNAVAILABLE carry a status; 400/429 only a message.
  if (!data.status) {
    throw new Error(data.message ?? `Request failed (HTTP ${response.status})`)
  }
  return data as AskResponse
}
