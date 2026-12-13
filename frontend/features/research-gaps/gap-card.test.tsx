import { describe, expect, it } from "vitest";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderWithProviders } from "@/tests/utils";
import { makeCitation } from "@/tests/fixtures";
import type { ResearchGap } from "@/types/api";
import { GapCard } from "./gap-card";

const base: ResearchGap = {
  id: "g1",
  title: "No evaluation on noisy input",
  description: "Evaluated only on clean text [S1].",
  category: "missing_evaluation",
  evidence_type: "evidence_supported",
  evidence: [{ quote: "we only evaluate on clean corpora", citation: "S1", verified: true }],
  why_it_matters: "Real data is noisy.",
  future_direction: "Test on noisy corpora.",
  citations: ["S1"],
};

describe("GapCard", () => {
  it("clearly labels evidence-supported gaps and shows verified quotes with their source", async () => {
    renderWithProviders(<GapCard gap={base} citations={{ S1: makeCitation() }} />);
    expect(screen.getByText("Evidence-supported")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Expand details" }));
    expect(screen.getByText(/we only evaluate on clean corpora/)).toBeInTheDocument();
    expect(screen.getByText("quote verified in source")).toBeInTheDocument();
  });

  it("labels model hypotheses differently and warns there is no verified evidence", async () => {
    renderWithProviders(<GapCard gap={{ ...base, evidence_type: "model_hypothesis", evidence: [] }} citations={{}} />);
    expect(screen.getByText("Model hypothesis")).toBeInTheDocument();
    expect(screen.queryByText("Evidence-supported")).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Expand details" }));
    expect(screen.getByText(/Treat it as a suggestion/)).toBeInTheDocument();
  });

  it("flags an unverified quote instead of presenting it as evidence", async () => {
    renderWithProviders(<GapCard gap={{ ...base, evidence: [{ quote: "paraphrased claim", citation: "S1", verified: false }] }} citations={{ S1: makeCitation() }} />);
    await userEvent.click(screen.getByRole("button", { name: "Expand details" }));
    expect(screen.getByText("not found verbatim")).toBeInTheDocument();
  });
});
