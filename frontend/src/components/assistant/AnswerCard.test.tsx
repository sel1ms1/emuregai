import { render, screen } from "@testing-library/react"
import { expect, test } from "vitest"

import { AnswerCard } from "./AnswerCard"

const passage = {
  unit_id: "sample",
  document_title: "Regulations",
  source_url: "https://mevzuat.emu.edu.tr/example.htm",
  quote: "Earlier clause. Selected clause.",
  excerpts: ["Selected clause."],
}

test("the source card and destination use the selected clause", () => {
  const source_fragment = "#:~:text=Selected%20clause"
  render(
    <AnswerCard
      response={{
        status: "SEARCH_PREVIEW",
        results: [{ ...passage, source_fragment }],
      }}
      contactsLabel="Contacts"
    />
  )
  expect(screen.getByRole("link")).toHaveAttribute(
    "href",
    passage.source_url + source_fragment
  )
  expect(screen.queryByText(/Earlier clause/)).not.toBeInTheDocument()
})

test("keeps the official URL for a citation without a unique target", () => {
  render(
    <AnswerCard
      response={{ status: "ANSWER", citations: [passage] }}
      contactsLabel="Contacts"
    />
  )
  expect(screen.getByRole("link")).toHaveAttribute("href", passage.source_url)
})
