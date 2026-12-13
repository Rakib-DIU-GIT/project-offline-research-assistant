import { beforeEach, describe, expect, it } from "vitest";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderWithProviders } from "@/tests/utils";
import { makeCitation } from "@/tests/fixtures";
import { useUiStore } from "@/stores/ui-store";
import { CitedMarkdown, linkifyCitations, stripUnknownMarkers } from "./cited-markdown";

beforeEach(() => useUiStore.setState({ activeCitation: null }));

describe("CitedMarkdown", () => {
  it("turns known [S#] markers into clickable chips that open the citation", async () => {
    const citation = makeCitation({ page: 4 });
    renderWithProviders(<CitedMarkdown text="BLEU improved [S1]. **Bold** claim." citations={{ S1: citation }} />);
    const chip = screen.getByRole("button", { name: /Open source S1.*page 4/ });
    await userEvent.click(chip);
    expect(useUiStore.getState().activeCitation).toEqual(citation);
    expect(screen.getByText("Bold").tagName).toBe("STRONG");
  });

  it("never renders a marker that has no backing source metadata", () => {
    renderWithProviders(<CitedMarkdown text="Real [S1] and invented [S9]." citations={{ S1: makeCitation() }} />);
    expect(screen.getAllByRole("button")).toHaveLength(1);
    expect(screen.queryByText("S9")).not.toBeInTheDocument();
    expect(document.body.textContent).not.toContain("[S9]");
  });

  it("does not execute or link javascript: urls in model output", () => {
    renderWithProviders(<CitedMarkdown text="[click](javascript:alert(1))" citations={{}} />);
    for (const a of Array.from(document.querySelectorAll("a"))) {
      expect(a.getAttribute("href") ?? "").not.toMatch(/^javascript:/i);
    }
  });

  it("helpers: linkify and strip unknown markers", () => {
    expect(linkifyCitations("a [S1] b [S12]")).toBe("a [S1](cite:S1) b [S12](cite:S12)");
    expect(stripUnknownMarkers("a [S1] b [S2]", { S1: makeCitation() })).toBe("a [S1] b ");
  });
});
