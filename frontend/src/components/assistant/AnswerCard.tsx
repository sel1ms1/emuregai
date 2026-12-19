import {
  Check,
  CircleAlert,
  Copy,
  ExternalLink,
  Phone,
  ThumbsDown,
  ThumbsUp,
} from "lucide-react"
import { useState, type ReactNode } from "react"

import type { AskResponse } from "@/lib/api"
import { excerptText, passagesOf, replyText, sourceLink } from "@/lib/answers"
import { cn } from "@/lib/utils"

type Tone = "amber" | "red" | "blue"

const NOTICES: Record<string, { label: string; tone: Tone; text?: string }> = {
  OUT_OF_SCOPE: {
    label: "Outside the regulations",
    tone: "amber",
    text: "This question is outside the scope of EMU student regulations, so I can't answer it. Please consult your academic advisor.",
  },
  NO_EVIDENCE: { label: "No official answer found", tone: "amber" },
  AMBIGUOUS: { label: "Needs clarification", tone: "blue" },
  UNVERIFIED_SOURCES: { label: "Sources not yet verified", tone: "amber" },
  UNSUPPORTED_LANGUAGE: { label: "English only for now", tone: "blue" },
  SERVICE_UNAVAILABLE: { label: "Service unavailable", tone: "red" },
  PROFILE_REQUIRED: { label: "Profile needed", tone: "blue" },
}

// A search that ran but kept no passage above the similarity threshold.
const NO_MATCH = {
  label: "No matching passage",
  tone: "amber" as const,
  text: "I couldn't find a regulation passage that directly answers this. Try adding details such as the course code or your situation, or contact your academic advisor.",
}

const TONES: Record<Tone, string> = {
  amber: "bg-[#fdf1dc] text-[#a3620a]",
  red: "bg-red-50 text-red-700",
  blue: "bg-[#eaf3fc] text-[#16406f]",
}

export function AnswerCard({
  response,
  contactsLabel,
  onOpenSource,
}: {
  response: AskResponse
  onOpenSource?: () => boolean
  // The portal's own label for the student's academic contacts page.
  contactsLabel: string
}) {
  const passages = passagesOf(response)
  const searched =
    response.status === "SEARCH_PREVIEW" || response.status === "ANSWER"
  const notice = NOTICES[response.status] ?? (searched ? NO_MATCH : undefined)

  if (!passages.length) {
    return (
      <div className="space-y-3 rounded-2xl border border-slate-200 bg-white p-4 text-[15px] leading-relaxed shadow-sm">
        {notice && (
          <span
            className={cn(
              "inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-sm font-semibold",
              TONES[notice.tone]
            )}
          >
            <CircleAlert className="size-4" />
            {notice.label}
          </span>
        )}
        <p>{notice?.text ?? response.message}</p>
        {response.clarification && (
          <p className="rounded-lg bg-[#eaf3fc] px-3 py-2 text-sm text-[#16406f]">
            {response.clarification}
          </p>
        )}
        {response.status === "OUT_OF_SCOPE" && (
          <a
            href="#academic-contacts"
            className="inline-flex items-center gap-2 rounded-xl border border-slate-300 px-4 py-2 font-semibold text-[#16406f] hover:bg-slate-50"
          >
            <Phone className="size-4" />
            {contactsLabel}
          </a>
        )}
      </div>
    )
  }

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="space-y-2 text-[15px] leading-relaxed">
        {passages.map((passage, i) => (
          <p key={passage.unit_id}>
            {excerptText(passage)}{" "}
            <span className="font-semibold text-[#1a7fd4]">[{i + 1}]</span>
          </p>
        ))}
      </div>
      {response.clarification && (
        <p className="mt-3 rounded-lg bg-[#eaf3fc] px-3 py-2 text-sm text-[#16406f]">
          {response.clarification}
        </p>
      )}
      <p className="mt-4 text-xs font-semibold tracking-[0.15em] text-slate-500">
        {passages.length > 1 ? "SOURCES" : "SOURCE"}
      </p>
      {passages.some((p) => p.source_verified === false) && (
        <p className="text-xs text-slate-500">
          Search preview · sources awaiting editorial review
        </p>
      )}
      <div className="mt-2 space-y-2">
        {passages.map((passage, i) => (
          <div
            key={passage.unit_id}
            className="rounded-xl border-l-4 border-[#1a7fd4] bg-[#f3f7fc] px-4 py-3"
          >
            <p className="font-semibold text-[#16406f]">
              <span className="mr-1 text-[#1a7fd4]">[{i + 1}]</span>
              {passage.document_title}
            </p>
            {passage.source_heading && (
              <p className="text-sm text-slate-500">{passage.source_heading}</p>
            )}
            <p className="mt-1 line-clamp-3 text-sm text-slate-700 italic">
              “{excerptText(passage)}”
            </p>
            <a
              href={sourceLink(passage)}
              onClick={(event) => {
                if (
                  event.ctrlKey ||
                  event.metaKey ||
                  event.shiftKey ||
                  event.altKey
                )
                  return
                if (onOpenSource && !onOpenSource()) {
                  event.preventDefault()
                  window.open(
                    event.currentTarget.href,
                    "_blank",
                    "noopener,noreferrer"
                  )
                }
              }}
              rel="noopener noreferrer"
              className="mt-1 inline-flex items-center gap-1 text-sm font-medium text-[#1a7fd4] hover:underline"
            >
              View on mevzuat.emu.edu.tr
              <ExternalLink className="size-3.5" />
            </a>
          </div>
        ))}
      </div>
      <Actions text={replyText(response)} />
    </div>
  )
}

function Actions({ text }: { text: string }) {
  const [vote, setVote] = useState<"up" | "down" | null>(null)
  const [copied, setCopied] = useState(false)

  async function copy() {
    try {
      await navigator.clipboard.writeText(text)
      setCopied(true)
      setTimeout(() => setCopied(false), 1500)
    } catch {
      // Clipboard access can be refused; copying is optional.
    }
  }

  return (
    <div className="mt-3 flex gap-1 text-slate-500">
      <ActionButton label="Copy answer" onClick={copy}>
        {copied ? <Check className="size-4" /> : <Copy className="size-4" />}
      </ActionButton>
      <ActionButton
        label="Helpful"
        active={vote === "up"}
        onClick={() => setVote(vote === "up" ? null : "up")}
      >
        <ThumbsUp className="size-4" />
      </ActionButton>
      <ActionButton
        label="Not helpful"
        active={vote === "down"}
        onClick={() => setVote(vote === "down" ? null : "down")}
      >
        <ThumbsDown className="size-4" />
      </ActionButton>
    </div>
  )
}

function ActionButton({
  label,
  active = false,
  onClick,
  children,
}: {
  label: string
  active?: boolean
  onClick: () => void
  children: ReactNode
}) {
  return (
    <button
      type="button"
      aria-label={label}
      aria-pressed={active}
      onClick={onClick}
      className={cn(
        "rounded-lg p-2 hover:bg-slate-100 hover:text-[#16406f]",
        active && "bg-[#eaf3fc] text-[#1a7fd4]"
      )}
    >
      {children}
    </button>
  )
}
