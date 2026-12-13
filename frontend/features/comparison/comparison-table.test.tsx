import { describe, expect, it } from "vitest";
import { screen, within } from "@testing-library/react";
import { renderWithProviders } from "@/tests/utils";
import { makeCitation } from "@/tests/fixtures";
import type { ComparisonResult } from "@/types/api";
import { ComparisonTable } from "./comparison-table";

const result: ComparisonResult = {
  fields: ["objective", "dataset"],
  citations: { S1: makeCitation() },
  rows: [
    {
      document_id: "d1",
      title: "Paper One",
      cells: {
        objective: { value: "Improve BLEU on low-resource pairs [S1]", reported: true, citations: ["S1"] },
        dataset: { value: "Not reported in the paper", reported: false, citations: [] },
      },
    },
    { document_id: "d2", title: "Paper Two", cells: {} },
  ],
};

describe("ComparisonTable", () => {
  it("renders extracted values with citation chips and states missing data explicitly", () => {
    renderWithProviders(<ComparisonTable result={result} />);
    const matrix = screen.getByTestId("comparison-matrix");
    expect(within(matrix).getByText("Paper One")).toBeInTheDocument();
    expect(within(matrix).getByText(/Improve BLEU on low-resource pairs/)).toBeInTheDocument();
    expect(within(matrix).getByRole("button", { name: /Open source S1/ })).toBeInTheDocument();
    // dataset for paper one + both cells for paper two (missing cells) → never blank, never guessed
    expect(within(matrix).getAllByText("Not reported in the paper")).toHaveLength(3);
  });

  it("uses the table inside its own scroll container (no page-level horizontal overflow)", () => {
    renderWithProviders(<ComparisonTable result={result} />);
    expect(screen.getByTestId("comparison-matrix").className).toContain("overflow-x-auto");
  });
});
