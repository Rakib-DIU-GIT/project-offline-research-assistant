import { describe, expect, it } from "vitest";
import { parseDataset, parseKValues } from "./dataset";

const valid = {
  name: "set",
  questions: [{ id: "q1", question: "What?", relevant: [{ document: "paper.pdf", pages: [3] }] }],
};

describe("evaluation dataset validation", () => {
  it("accepts a well-formed dataset", () => {
    expect(parseDataset(JSON.stringify(valid)).dataset?.questions).toHaveLength(1);
  });
  it.each([
    ["not json", "{oops", /valid JSON/],
    ["missing name", JSON.stringify({ ...valid, name: "" }), /name/],
    ["no questions", JSON.stringify({ name: "x", questions: [] }), /questions/],
    ["missing relevant", JSON.stringify({ name: "x", questions: [{ id: "q", question: "?", relevant: [] }] }), /relevant/],
    ["duplicate ids", JSON.stringify({ name: "x", questions: [valid.questions[0], valid.questions[0]] }), /Duplicate/],
  ])("rejects %s", (_n, text, msg) => {
    expect(parseDataset(text).error).toMatch(msg);
  });
  it("parses K values", () => {
    expect(parseKValues("5, 1 3,3")).toEqual([1, 3, 5]);
    expect(parseKValues("0")).toBeNull();
    expect(parseKValues("a")).toBeNull();
    expect(parseKValues("")).toBeNull();
  });
});
