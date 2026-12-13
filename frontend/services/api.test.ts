import { describe, expect, it } from "vitest";
import { http, HttpResponse } from "msw";
import { server } from "@/tests/server";
import { ApiError, request } from "./api";
import { documentsApi } from "./documents";
import { analysisApi } from "./analysis";

const BASE = "http://localhost:8000";

describe("api client", () => {
  it("returns parsed JSON on success", async () => {
    server.use(http.get(`${BASE}/api/documents`, () => HttpResponse.json([{ id: "1" }])));
    await expect(documentsApi.list()).resolves.toEqual([{ id: "1" }]);
  });

  it("maps backend error envelopes to ApiError with code and status", async () => {
    server.use(
      http.get(`${BASE}/api/documents/x`, () =>
        HttpResponse.json({ error: { code: "not_found", message: "Document not found" } }, { status: 404 }),
      ),
    );
    const err = await documentsApi.get("x").catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err).toMatchObject({ code: "not_found", status: 404, message: "Document not found" });
  });

  it("handles 204 responses", async () => {
    server.use(http.delete(`${BASE}/api/documents/1`, () => new HttpResponse(null, { status: 204 })));
    await expect(documentsApi.remove("1")).resolves.toBeUndefined();
  });

  it("reports an unreachable backend with setup guidance", async () => {
    server.use(http.get(`${BASE}/api/health`, () => HttpResponse.error()));
    const err = (await request("/api/health").catch((e) => e)) as ApiError;
    expect(err).toMatchObject({ code: "backend_unreachable" });
    expect(err.message).toMatch(/backend/i);
  });

  it("sends JSON bodies for analysis requests", async () => {
    let body: unknown;
    server.use(
      http.post(`${BASE}/api/research/chat`, async ({ request: r }) => {
        body = await r.json();
        return HttpResponse.json({ analysis_id: "a1" }, { status: 202 });
      }),
    );
    await expect(analysisApi.chat({ query: "hi", document_ids: ["d1"] })).resolves.toEqual({ analysis_id: "a1" });
    expect(body).toEqual({ query: "hi", document_ids: ["d1"] });
  });
});
