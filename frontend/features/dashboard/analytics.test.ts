import { describe, expect, it } from "vitest";
import { makeDoc } from "@/tests/fixtures";
import { buildAnalytics } from "./analytics";

describe("buildAnalytics", () => {
  it("aggregates only ready papers from real document metadata", () => {
    const data = buildAnalytics([
      makeDoc({ id: "1", year: 2022, keywords: ["NLP", "attention"], num_chunks: 10 }),
      makeDoc({ id: "2", year: 2022, keywords: ["nlp"], num_chunks: 30 }),
      makeDoc({ id: "3", year: 2020, keywords: ["vision"], num_chunks: 5 }),
      makeDoc({ id: "4", status: "failed", year: 1999, keywords: ["ignored"], num_chunks: 99 }),
    ]);
    expect(data.years).toEqual([{ year: "2020", papers: 1 }, { year: "2022", papers: 2 }]);
    expect(data.keywords[0]).toEqual({ name: "nlp", papers: 2 });
    expect(data.keywords.map((k) => k.name)).not.toContain("ignored");
    expect(data.chunks[0].chunks).toBe(30);
  });
});
