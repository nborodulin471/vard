import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { useNotebooks } from "./useNotebooks";
import {
  createNotebookRequest,
  importNotebookRequest,
  listProjectNotebooks,
} from "../api/notebooksApi";
import type { Notebook } from "../types/ide";
import type { AppNotebookDocument, NotebookImportResponse } from "../types/notebookTransfer";

vi.mock("../api/notebooksApi", () => ({
  createNotebookRequest: vi.fn(),
  importNotebookRequest: vi.fn(),
  listProjectNotebooks: vi.fn(),
}));

const mockedCreateNotebookRequest = vi.mocked(createNotebookRequest);
const mockedImportNotebookRequest = vi.mocked(importNotebookRequest);
const mockedListProjectNotebooks = vi.mocked(listProjectNotebooks);

const buildNotebook = (overrides?: Partial<Notebook>): Notebook => ({
  id: 1,
  project_id: 10,
  title: "Notebook",
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
  ...overrides,
});

const importPayload: AppNotebookDocument = {
  format: "collab_ide_notebook",
  version: "1.0",
  notebook: {
    title: "Imported",
    metadata: {},
  },
  cells: [],
};

describe("useNotebooks", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("loads notebooks for selected project", async () => {
    mockedListProjectNotebooks.mockResolvedValueOnce([
      buildNotebook({ id: 2, title: "B" }),
      buildNotebook({ id: 1, title: "A" }),
    ]);

    const { result } = renderHook(() => useNotebooks(10));

    await waitFor(() => {
      expect(result.current.notebooks.map((notebook) => notebook.id)).toEqual([2, 1]);
    });
  });

  it("clears stale notebooks and error when project becomes null", async () => {
    mockedListProjectNotebooks.mockResolvedValueOnce([buildNotebook({ id: 1 })]);

    const { result, rerender } = renderHook(({ projectId }) => useNotebooks(projectId), {
      initialProps: { projectId: 10 as number | null },
    });

    await waitFor(() => {
      expect(result.current.notebooks).toHaveLength(1);
    });

    rerender({ projectId: null });

    await waitFor(() => {
      expect(result.current.notebooks).toEqual([]);
    });
    expect(result.current.error).toBeNull();
  });

  it("replaces duplicate notebook on import instead of appending a second copy", async () => {
    mockedListProjectNotebooks.mockResolvedValueOnce([buildNotebook({ id: 7, title: "Old title" })]);
    mockedImportNotebookRequest.mockResolvedValueOnce({
      format: "app_json",
      notebook: buildNotebook({ id: 7, title: "Imported title" }),
      imported_cells: 3,
    } satisfies NotebookImportResponse);

    const { result } = renderHook(() => useNotebooks(10));

    await waitFor(() => {
      expect(result.current.notebooks).toHaveLength(1);
    });

    await act(async () => {
      await result.current.importNotebook(importPayload);
    });

    expect(result.current.notebooks).toEqual([buildNotebook({ id: 7, title: "Imported title" })]);
  });

  it("removes optimistic notebook when create request fails", async () => {
    mockedListProjectNotebooks.mockResolvedValueOnce([]);
    mockedCreateNotebookRequest.mockRejectedValueOnce(new Error("Create failed"));

    const { result } = renderHook(() => useNotebooks(10));

    await waitFor(() => {
      expect(result.current.notebooks).toEqual([]);
    });

    await act(async () => {
      await result.current.createNotebook("Demo");
    });

    expect(result.current.notebooks).toEqual([]);
    expect(result.current.error).toBe("Create failed");
  });
});
