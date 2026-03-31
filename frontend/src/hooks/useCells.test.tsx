import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { useCells } from "./useCells";
import {
  createCellRequest,
  deleteCellRequest,
  listNotebookCells,
  runCellRequest,
  updateCellRequest,
} from "../api/cellsApi";
import type { Cell } from "../types/ide";

vi.mock("../api/cellsApi", () => ({
  createCellRequest: vi.fn(),
  deleteCellRequest: vi.fn(),
  listNotebookCells: vi.fn(),
  runCellRequest: vi.fn(),
  updateCellRequest: vi.fn(),
}));

const mockedCreateCellRequest = vi.mocked(createCellRequest);
const mockedDeleteCellRequest = vi.mocked(deleteCellRequest);
const mockedListNotebookCells = vi.mocked(listNotebookCells);
const mockedRunCellRequest = vi.mocked(runCellRequest);
const mockedUpdateCellRequest = vi.mocked(updateCellRequest);

const buildCell = (overrides?: Partial<Cell>): Cell => ({
  id: 1,
  notebook_id: 10,
  order_index: 0,
  type: "code",
  language: "python",
  source: "print('x')",
  output: null,
  execution_status: "idle",
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
  ...overrides,
});

describe("useCells", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("loads notebook cells in stable order", async () => {
    mockedListNotebookCells.mockResolvedValueOnce([
      buildCell({ id: 3, order_index: 2 }),
      buildCell({ id: 2, order_index: 0 }),
      buildCell({ id: 1, order_index: 1 }),
    ]);

    const { result } = renderHook(() => useCells(10, true));

    await waitFor(() => {
      expect(result.current.cells.map((cell) => cell.id)).toEqual([2, 1, 3]);
    });
  });

  it("restores deleted cell when delete request fails", async () => {
    mockedListNotebookCells.mockResolvedValueOnce([
      buildCell({ id: 1, order_index: 0 }),
      buildCell({ id: 2, order_index: 1 }),
    ]);
    mockedDeleteCellRequest.mockRejectedValueOnce(new Error("Delete failed"));

    const { result } = renderHook(() => useCells(10, true));

    await waitFor(() => {
      expect(result.current.cells).toHaveLength(2);
    });

    await act(async () => {
      await result.current.deleteCell(2);
    });

    expect(result.current.cells.map((cell) => cell.id)).toEqual([1, 2]);
    expect(result.current.error).toBe("Delete failed");
  });

  it("restores original order when move request fails", async () => {
    mockedListNotebookCells.mockResolvedValueOnce([
      buildCell({ id: 1, order_index: 0 }),
      buildCell({ id: 2, order_index: 1 }),
    ]);
    mockedUpdateCellRequest.mockRejectedValue(new Error("Move failed"));

    const { result } = renderHook(() => useCells(10, true));

    await waitFor(() => {
      expect(result.current.cells.map((cell) => cell.id)).toEqual([1, 2]);
    });

    await act(async () => {
      await result.current.moveCell(2, "up");
    });

    expect(result.current.cells.map((cell) => [cell.id, cell.order_index])).toEqual([
      [1, 0],
      [2, 1],
    ]);
    expect(result.current.error).toBe("Move failed");
  });

  it("restores previous cell state when execution fails", async () => {
    mockedListNotebookCells.mockResolvedValueOnce([
      buildCell({
        id: 5,
        order_index: 0,
        source: "print('before')",
        output: { output_type: "text", text: { stdout: "ok", stderr: "", result: null }, table: null, error: null },
        execution_status: "succeeded",
      }),
    ]);
    mockedRunCellRequest.mockRejectedValueOnce(new Error("Run failed"));

    const { result } = renderHook(() => useCells(10, true));

    await waitFor(() => {
      expect(result.current.cells[0]?.id).toBe(5);
    });

    await act(async () => {
      await result.current.runCell(5, {
        language: "python",
        source: "print('after')",
      });
    });

    expect(result.current.cells[0]).toMatchObject({
      id: 5,
      source: "print('before')",
      execution_status: "succeeded",
    });
    expect(result.current.error).toBe("Run failed");
  });

  it("returns a clear error without calling write APIs in read-only mode", async () => {
    mockedListNotebookCells.mockResolvedValueOnce([buildCell({ id: 9, order_index: 0 })]);

    const { result } = renderHook(() => useCells(10, false));

    await waitFor(() => {
      expect(result.current.cells[0]?.id).toBe(9);
    });

    await act(async () => {
      await result.current.deleteCell(9);
    });

    expect(result.current.error).toBe("Notebook is read-only for your role.");
    expect(mockedDeleteCellRequest).not.toHaveBeenCalled();
    expect(mockedCreateCellRequest).not.toHaveBeenCalled();
  });
});
