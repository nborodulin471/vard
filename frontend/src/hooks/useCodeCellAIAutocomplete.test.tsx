import { act, renderHook } from "@testing-library/react";
import { vi } from "vitest";
import { useCodeCellAIAutocomplete } from "./useCodeCellAIAutocomplete";
import { autocompleteCellSource } from "../api/aiApi";

vi.mock("../api/aiApi", () => ({
  autocompleteCellSource: vi.fn(),
}));

const mockedAutocomplete = vi.mocked(autocompleteCellSource);

interface FakeModel {
  getValue: () => string;
  getOffsetAt: (position: { lineNumber: number; column: number }) => number;
}

interface FakeEditor {
  getModel: () => FakeModel | null;
  getPosition: () => { lineNumber: number; column: number } | null;
}

const createEditor = (source: string): FakeEditor => {
  return {
    getModel: () => ({
      getValue: () => source,
      getOffsetAt: () => source.length,
    }),
    getPosition: () => ({ lineNumber: 1, column: source.length + 1 }),
  };
};

describe("useCodeCellAIAutocomplete", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("AI-AUT-001: returns insert text from API response for inline completion", async () => {
    mockedAutocomplete.mockResolvedValueOnce({
      provider: "ollama",
      model: "deepseek-coder:1.3b",
      suggestion: {
        label: "AI completion",
        insert_text: "x + y",
        detail: "Generated",
      },
    });

    const { result } = renderHook(() =>
      useCodeCellAIAutocomplete({
        cellId: 1,
        language: "python",
      }),
    );

    const editor = createEditor("result = ");
    let completion: { insertText: string; detail: string } | null = null;
    await act(async () => {
      completion = await result.current.requestSuggestionAtCursor(editor as never);
    });

    expect(mockedAutocomplete).toHaveBeenCalledTimes(1);
    expect(completion).toEqual({
      insertText: "x + y",
      detail: "Generated",
    });
  });

  it("AI-AUT-002: aborts previous request and ignores stale result", async () => {
    mockedAutocomplete
      .mockImplementationOnce((_payload, signal) => {
        return new Promise((_, reject) => {
          signal?.addEventListener("abort", () => {
            reject(new DOMException("Aborted", "AbortError"));
          });
        });
      })
      .mockResolvedValueOnce({
        provider: "ollama",
        model: "deepseek-coder:1.3b",
        suggestion: {
          label: "AI completion",
          insert_text: "fresh_result",
          detail: null,
        },
      });

    const { result } = renderHook(() =>
      useCodeCellAIAutocomplete({
        cellId: 2,
        language: "python",
      }),
    );

    const editor = createEditor("value = ");
    let stalePromise!: Promise<{ insertText: string; detail: string } | null>;
    let freshPromise!: Promise<{ insertText: string; detail: string } | null>;
    await act(async () => {
      stalePromise = result.current.requestSuggestionAtCursor(editor as never);
      freshPromise = result.current.requestSuggestionAtCursor(editor as never);
    });

    await expect(stalePromise).resolves.toBeNull();
    await expect(freshPromise).resolves.toEqual({
      insertText: "fresh_result",
      detail: "ollama/deepseek-coder:1.3b",
    });
  });

  it("AI-AUT-003: returns null when request fails", async () => {
    mockedAutocomplete.mockRejectedValue(new Error("network down"));

    const hook = renderHook(() =>
      useCodeCellAIAutocomplete({
        cellId: 3,
        language: "python",
      }),
    );

    let resultOnError: { insertText: string; detail: string } | null = null;
    await act(async () => {
      resultOnError = await hook.result.current.requestSuggestionAtCursor(createEditor("import") as never);
    });
    expect(resultOnError).toBeNull();
  });

  it("AI-AUT-004: returns null when backend suggests null completion", async () => {
    mockedAutocomplete.mockResolvedValueOnce({
      provider: "ollama",
      model: "deepseek-coder:1.3b",
      suggestion: null,
    });

    const { result } = renderHook(() =>
      useCodeCellAIAutocomplete({
        cellId: 6,
        language: "python",
      }),
    );

    let completion: { insertText: string; detail: string } | null = null;
    await act(async () => {
      completion = await result.current.requestSuggestionAtCursor(createEditor("x = ") as never);
    });
    expect(completion).toBeNull();
  });
});
