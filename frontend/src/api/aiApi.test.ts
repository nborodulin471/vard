import { describe, expect, it, vi } from "vitest";
import { autocompleteCellSource, suggestCellImprovement } from "./aiApi";
import { apiPost } from "./http";

vi.mock("./http", () => ({
  apiPost: vi.fn(),
}));

const mockedApiPost = vi.mocked(apiPost);

describe("aiApi", () => {
  it("returns suggest response without extra transformation when backend answered normally", async () => {
    mockedApiPost.mockResolvedValueOnce({
      response: "Упростите выражение и уберите дублирование.",
    });

    await expect(
      suggestCellImprovement({
        cell_id: 1,
        language: "python",
        source: "print('x')",
        notebook_context: [],
        schema_context: null,
        chat_history: [],
      }),
    ).resolves.toEqual({
      response: "Упростите выражение и уберите дублирование.",
    });
  });

  it("normalizes low-level AI transport errors into demo-safe message", async () => {
    mockedApiPost.mockRejectedValueOnce(new Error("POST /api/v1/ai/suggest failed with status 500"));

    await expect(
      suggestCellImprovement({
        cell_id: 1,
        language: "python",
        source: "print('x')",
        notebook_context: [],
        schema_context: null,
        chat_history: [],
      }),
    ).rejects.toThrow("AI service is temporarily unavailable. Check /api/v1/ai/health.");
  });

  it("preserves AbortError for autocomplete cancellation", async () => {
    const abortError = new DOMException("Aborted", "AbortError");
    mockedApiPost.mockRejectedValueOnce(abortError);

    await expect(
      autocompleteCellSource(
        {
          cell_id: 2,
          language: "python",
          source: "value = ",
          cursor_offset: 8,
          notebook_context: [],
          schema_context: null,
        },
        new AbortController().signal,
      ),
    ).rejects.toBe(abortError);
  });
});
