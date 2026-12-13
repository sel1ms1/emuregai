import {
  ArrowUp,
  Info,
  LoaderCircle,
  Maximize2,
  Minimize2,
  Sparkles,
  X,
} from "lucide-react"
import { useEffect, useRef, useState } from "react"

import { AnswerCard } from "@/components/assistant/AnswerCard"
import {
  askQuestion,
  type AskResponse,
  type HistoryItem,
  type StudentProfile,
} from "@/lib/api"
import { replyText } from "@/lib/answers"
import { cn } from "@/lib/utils"

type Turn = {
  id: number
  question: string
  response?: AskResponse
  error?: string
}

type SourceReturn = { turns: Turn[]; draft: string; expanded: boolean }

const EXAMPLES = [
  "Do I have to attend all of my classes?",
  "What happens if my CGPA falls below 2.00?",
  "Can I take a course together with its prerequisite?",
]

// Rejected or failed turns must not steer the interpretation of later questions.
const EXCLUDED_FROM_HISTORY = new Set([
  "OUT_OF_SCOPE",
  "UNSUPPORTED_LANGUAGE",
  "SERVICE_UNAVAILABLE",
])

export function AssistantPanel({
  profile,
  contactsLabel,
  onClose,
}: {
  profile: StudentProfile
  contactsLabel: string
  onClose: () => void
}) {
  const [saved] = useState<SourceReturn | undefined>(
    () => window.history.state?.sourceReturn
  )
  const [turns, setTurns] = useState<Turn[]>(saved?.turns ?? [])
  const [draft, setDraft] = useState(saved?.draft ?? "")
  const [busy, setBusy] = useState(false)
  const [expanded, setExpanded] = useState(saved?.expanded ?? false)
  const endRef = useRef<HTMLDivElement>(null)
  const nextId = useRef(saved?.turns.at(-1)?.id ?? 0)

  // Keep the chat on this history entry only while visiting an official source.
  // A new tab can resize after the browser has scrolled to the text fragment.
  function rememberForBack() {
    if (busy) return false
    try {
      window.history.replaceState(
        { ...window.history.state, sourceReturn: { turns, draft, expanded } },
        ""
      )
      return true
    } catch {
      return false // Keep the portal open if this history entry is too large.
    }
  }

  useEffect(() => {
    function clearReturn() {
      if (!window.history.state?.sourceReturn) return
      const state = { ...window.history.state }
      delete state.sourceReturn
      window.history.replaceState(state, "")
    }
    clearReturn()
    window.addEventListener("pageshow", clearReturn)
    return () => window.removeEventListener("pageshow", clearReturn)
  }, [])

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" })
  }, [turns])

  function history(): HistoryItem[] {
    const items: HistoryItem[] = []
    for (const turn of turns) {
      if (!turn.response || EXCLUDED_FROM_HISTORY.has(turn.response.status))
        continue
      items.push({ role: "user", content: turn.question.slice(0, 3000) })
      items.push({
        role: "assistant",
        content: replyText(turn.response).slice(0, 3000),
      })
    }
    // The API accepts at most 10 recent messages.
    return items.slice(-10)
  }

  async function send(question: string) {
    const text = question.trim()
    if (!text || busy) return
    const id = ++nextId.current
    const past = history()
    setTurns((prev) => [...prev, { id, question: text }])
    setDraft("")
    setBusy(true)
    try {
      const response = await askQuestion(text, profile, past)
      setTurns((prev) =>
        prev.map((t) => (t.id === id ? { ...t, response } : t))
      )
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error)
      setTurns((prev) =>
        prev.map((t) => (t.id === id ? { ...t, error: message } : t))
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <aside
      aria-label="Regulation Assistant"
      className={cn(
        "fixed inset-y-4 right-4 z-40 flex flex-col overflow-hidden rounded-3xl border border-slate-200 bg-[#f7f9fc] text-slate-800 shadow-2xl",
        expanded
          ? "w-[min(760px,calc(100vw-2rem))]"
          : "w-[min(460px,calc(100vw-2rem))]"
      )}
    >
      <header className="flex items-center gap-3 bg-gradient-to-br from-[#16406f] to-[#1d5592] px-5 py-4 text-white">
        <div className="grid size-11 place-items-center rounded-xl bg-white/15">
          <Sparkles className="size-6" />
        </div>
        <div className="flex-1">
          <h2 className="text-lg font-semibold">Regulation Assistant</h2>
          <p className="text-sm text-white/80">
            Answers from official EMU regulations
          </p>
        </div>
        <button
          type="button"
          aria-label={expanded ? "Collapse assistant" : "Expand assistant"}
          onClick={() => setExpanded(!expanded)}
          className="rounded-lg p-2 hover:bg-white/10"
        >
          {expanded ? (
            <Minimize2 className="size-5" />
          ) : (
            <Maximize2 className="size-5" />
          )}
        </button>
        <button
          type="button"
          aria-label="Close assistant"
          onClick={onClose}
          className="rounded-lg p-2 hover:bg-white/10"
        >
          <X className="size-5" />
        </button>
      </header>

      <div className="flex items-center gap-2 border-b border-slate-200 bg-[#eaf3fc] px-5 py-2 text-sm text-[#16406f]">
        <Info className="size-4 shrink-0 text-[#1a7fd4]" />
        Answers come only from mevzuat.emu.edu.tr · English for now
      </div>

      <div className="flex-1 space-y-5 overflow-y-auto px-5 py-4">
        {turns.length === 0 && (
          <div className="space-y-3">
            <p className="text-sm text-slate-600">
              Ask about attendance, registration, CGPA, prerequisites and other
              EMU student regulations. Every answer shows its official source.
            </p>
            <div className="flex flex-col gap-2">
              {EXAMPLES.map((example) => (
                <button
                  key={example}
                  type="button"
                  onClick={() => void send(example)}
                  className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-left text-sm text-[#16406f] hover:border-[#1a7fd4]"
                >
                  {example}
                </button>
              ))}
            </div>
          </div>
        )}

        {turns.map((turn) => (
          <div key={turn.id} className="space-y-3">
            <div className="flex justify-end">
              <p className="max-w-[85%] rounded-2xl rounded-br-md bg-[#1a7fd4] px-4 py-2.5 text-white">
                {turn.question}
              </p>
            </div>
            <div className="space-y-2">
              <p className="flex items-center gap-2 font-semibold text-[#16406f]">
                <span className="grid size-7 place-items-center rounded-full bg-[#16406f] text-white">
                  <Sparkles className="size-4" />
                </span>
                EMURegAI
              </p>
              {turn.response ? (
                <AnswerCard
                  response={turn.response}
                  onOpenSource={rememberForBack}
                  contactsLabel={contactsLabel}
                />
              ) : turn.error ? (
                <p className="rounded-2xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
                  {turn.error}
                </p>
              ) : (
                <p className="flex items-center gap-2 text-sm text-slate-500">
                  <LoaderCircle className="size-4 animate-spin" />
                  Searching the regulations…
                </p>
              )}
            </div>
          </div>
        ))}
        <div ref={endRef} />
      </div>

      <form
        onSubmit={(event) => {
          event.preventDefault()
          void send(draft)
        }}
        className="border-t border-slate-200 bg-white px-4 pt-3 pb-2"
      >
        <div className="flex items-center gap-2 rounded-2xl border-2 border-[#d6e6f7] bg-white p-1.5 pl-4 focus-within:border-[#1a7fd4]">
          <input
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            placeholder="Ask a question about EMU regulations..."
            aria-label="Your question"
            maxLength={3000}
            className="flex-1 bg-transparent py-2 outline-none placeholder:text-slate-400"
          />
          <button
            type="submit"
            aria-label="Send"
            disabled={busy || !draft.trim()}
            className="grid size-10 place-items-center rounded-xl bg-[#1a7fd4] text-white disabled:opacity-50"
          >
            <ArrowUp className="size-5" />
          </button>
        </div>
        <p className="mt-2 text-center text-xs text-slate-500">
          EMURegAI answers only from official regulations. Confirm important
          decisions with your advisor.
        </p>
      </form>
    </aside>
  )
}
