import type { AskResponse, Passage } from "@/lib/api"

export function passagesOf(response: AskResponse): Passage[] {
  return response.results ?? response.citations ?? []
}

export function excerptText(passage: Passage): string {
  return (passage.excerpts ?? [passage.quote]).join(" … ")
}

/** Plain text of a reply, used for copying and as conversation history. */
export function replyText(response: AskResponse): string {
  const passages = passagesOf(response)
  const body = passages.length
    ? passages.map((p, i) => `${excerptText(p)} [${i + 1}]`).join("\n")
    : (response.message ?? "")
  return response.clarification ? `${body}\n${response.clarification}` : body
}
