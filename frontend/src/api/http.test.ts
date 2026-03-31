import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { apiDelete, apiGet, apiPost, apiPostForm } from "./http";
import { storeAuthToken } from "../auth/tokenStorage";

describe("http api helpers", () => {
  const originalFetch = globalThis.fetch;

  beforeEach(() => {
    vi.restoreAllMocks();
    storeAuthToken(null);
  });

  afterEach(() => {
    globalThis.fetch = originalFetch;
    storeAuthToken(null);
  });

  it("adds auth header for JSON requests and parses successful response", async () => {
    storeAuthToken("secret-token");
    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ id: 1, name: "Demo" }),
      headers: new Headers({ "content-type": "application/json" }),
    }) as typeof fetch;

    await expect(apiGet<{ id: number; name: string }>("/api/v1/projects")).resolves.toEqual({
      id: 1,
      name: "Demo",
    });

    expect(globalThis.fetch).toHaveBeenCalledWith("http://localhost:8000/api/v1/projects", {
      method: "GET",
      headers: {
        Authorization: "Bearer secret-token",
      },
    });
  });

  it("extracts backend detail from validation-like JSON errors", async () => {
    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 422,
      json: async () => ({
        detail: [{ msg: "Field is required" }],
      }),
      headers: new Headers({ "content-type": "application/json" }),
    }) as typeof fetch;

    await expect(apiPost("/api/v1/projects", { name: "" })).rejects.toThrow("Field is required");
  });

  it("sends FormData without JSON content type and keeps auth header", async () => {
    storeAuthToken("secret-token");
    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ uploaded: true }),
      headers: new Headers({ "content-type": "application/json" }),
    }) as typeof fetch;

    const payload = new FormData();
    payload.append("file", new Blob(["a,b\n1,2"], { type: "text/csv" }), "demo.csv");

    await expect(apiPostForm<{ uploaded: boolean }>("/api/v1/schema/import-csv", payload)).resolves.toEqual({
      uploaded: true,
    });

    expect(globalThis.fetch).toHaveBeenCalledWith("http://localhost:8000/api/v1/schema/import-csv", {
      method: "POST",
      headers: {
        Authorization: "Bearer secret-token",
      },
      body: payload,
    });
  });

  it("normalizes fetch network failures into a demo-safe message", async () => {
    globalThis.fetch = vi.fn().mockRejectedValue(new TypeError("Failed to fetch")) as typeof fetch;

    await expect(apiDelete("/api/v1/projects/1")).rejects.toThrow(
      "Cannot reach the server. Check that backend is running.",
    );
  });
});
