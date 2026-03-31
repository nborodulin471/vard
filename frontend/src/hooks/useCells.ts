import { useCallback, useEffect, useRef, useState } from "react";
import { createCellRequest, deleteCellRequest, listNotebookCells, runCellRequest, updateCellRequest } from "../api/cellsApi";
import type { Cell, CellMoveDirection, CellType, CreateCellPayload, RunCellPayload, UpdateCellPayload } from "../types/ide";
import type { CellEventType, NotebookCellEventServerMessage } from "../types/realtime";

interface RealtimeOptions {
  clientId: string;
  incomingEvent: NotebookCellEventServerMessage | null;
  sendEvent: (eventType: CellEventType, payload: Record<string, unknown>) => boolean;
}

const READ_ONLY_ERROR = "Notebook is read-only for your role.";

const sortCells = (cells: Cell[]): Cell[] => {
  return [...cells].sort((a, b) => a.order_index - b.order_index || a.id - b.id);
};

const applyCellPatch = (cell: Cell, payload: UpdateCellPayload): Cell => {
  return {
    ...cell,
    order_index: payload.order_index !== undefined ? payload.order_index : cell.order_index,
    type: payload.type !== undefined ? payload.type : cell.type,
    language: payload.language !== undefined ? payload.language : cell.language,
    source: payload.source !== undefined ? payload.source : cell.source,
    output: payload.output !== undefined ? payload.output : cell.output,
    execution_status: payload.execution_status !== undefined ? payload.execution_status : cell.execution_status,
  };
};

const rollbackCellPatch = (current: Cell, previous: Cell, payload: UpdateCellPayload): Cell => {
  const nextCell: Cell = { ...current };

  // Roll back only fields that still match failed optimistic values.
  // If field changed again after request started, keep the newest local value.
  if (payload.order_index !== undefined && current.order_index === payload.order_index) {
    nextCell.order_index = previous.order_index;
  }
  if (payload.type !== undefined && current.type === payload.type) {
    nextCell.type = previous.type;
  }
  if (payload.language !== undefined && current.language === payload.language) {
    nextCell.language = previous.language;
  }
  if (payload.source !== undefined && current.source === payload.source) {
    nextCell.source = previous.source;
  }
  if (payload.output !== undefined && current.output === payload.output) {
    nextCell.output = previous.output;
  }
  if (payload.execution_status !== undefined && current.execution_status === payload.execution_status) {
    nextCell.execution_status = previous.execution_status;
  }

  return nextCell;
};

const buildTemporaryCell = (notebookId: number, payload: CreateCellPayload): Cell => {
  const now = new Date().toISOString();
  return {
    id: -(Date.now() + Math.floor(Math.random() * 1000)),
    notebook_id: notebookId,
    order_index: payload.order_index,
    type: payload.type,
    language: payload.language,
    source: payload.source,
    output: payload.output ?? null,
    execution_status: payload.execution_status ?? "idle",
    created_at: now,
    updated_at: now,
  };
};

export const useCells = (notebookId: number | null, canEdit: boolean, realtime?: RealtimeOptions) => {
  const [cells, setCells] = useState<Cell[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const cellsRef = useRef<Cell[]>([]);

  useEffect(() => {
    cellsRef.current = cells;
  }, [cells]);

  const publishEvent = useCallback(
    (eventType: CellEventType, payload: Record<string, unknown>) => {
      if (!realtime) {
        return;
      }
      realtime.sendEvent(eventType, payload);
    },
    [realtime],
  );

  const loadCells = useCallback(async (): Promise<void> => {
    if (notebookId === null) {
      setCells([]);
      return;
    }

    setIsLoading(true);
    try {
      const data = await listNotebookCells(notebookId);
      setCells(sortCells(data));
      setError(null);
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Failed to load cells");
    } finally {
      setIsLoading(false);
    }
  }, [notebookId]);

  useEffect(() => {
    void loadCells();
  }, [loadCells]);

  useEffect(() => {
    if (notebookId === null || !realtime?.incomingEvent) {
      return;
    }

    const event = realtime.incomingEvent;
    if (event.notebook_id !== notebookId) {
      return;
    }
    if (event.source_client_id === realtime.clientId) {
      // Sender already applied optimistic update locally.
      return;
    }

    // MVP synchronization strategy: refresh canonical cells snapshot from backend on each remote event.
    void loadCells();
  }, [notebookId, realtime?.clientId, realtime?.incomingEvent, loadCells]);

  const createCell = async (payload: CreateCellPayload): Promise<void> => {
    if (notebookId === null) {
      return;
    }
    if (!canEdit) {
      setError(READ_ONLY_ERROR);
      return;
    }

    const tempCell = buildTemporaryCell(notebookId, payload);
    setCells((prev) => sortCells([...prev, tempCell]));

    try {
      const createdCell = await createCellRequest(notebookId, payload);
      setCells((prev) => sortCells(prev.map((cell) => (cell.id === tempCell.id ? createdCell : cell))));
      publishEvent("create_cell", {
        cell_id: createdCell.id,
        order_index: createdCell.order_index,
      });
      setError(null);
    } catch (createError) {
      // Rollback optimistic row on create failure.
      setCells((prev) => prev.filter((cell) => cell.id !== tempCell.id));
      setError(createError instanceof Error ? createError.message : "Failed to create cell");
    }
  };

  const updateCell = async (cellId: number, payload: UpdateCellPayload): Promise<void> => {
    if (!canEdit) {
      setError(READ_ONLY_ERROR);
      return;
    }

    let previousCell: Cell | null = null;
    setCells((current) => {
      previousCell = current.find((cell) => cell.id === cellId) ?? null;
      return sortCells(current.map((cell) => (cell.id === cellId ? applyCellPatch(cell, payload) : cell)));
    });

    try {
      const updatedCell = await updateCellRequest(cellId, payload);
      setCells((current) => sortCells(current.map((cell) => (cell.id === cellId ? updatedCell : cell))));
      publishEvent("update_cell", {
        cell_id: updatedCell.id,
        fields: Object.keys(payload),
      });
      setError(null);
    } catch (updateError) {
      if (previousCell !== null) {
        const rollbackBase = previousCell;
        setCells((current) =>
          sortCells(
            current.map((cell) => {
              if (cell.id !== cellId) {
                return cell;
              }
              return rollbackCellPatch(cell, rollbackBase, payload);
            }),
          ),
        );
      }
      setError(updateError instanceof Error ? updateError.message : "Failed to update cell");
    }
  };

  const deleteCell = async (cellId: number): Promise<void> => {
    if (!canEdit) {
      setError(READ_ONLY_ERROR);
      return;
    }

    const deletedCell = cellsRef.current.find((cell) => cell.id === cellId) ?? null;
    setCells((current) => current.filter((cell) => cell.id !== cellId));

    try {
      await deleteCellRequest(cellId);
      publishEvent("delete_cell", { cell_id: cellId });
      setError(null);
    } catch (deleteError) {
      if (deletedCell !== null) {
        setCells((current) => {
          if (current.some((cell) => cell.id === deletedCell.id)) {
            return current;
          }
          return sortCells([...current, deletedCell]);
        });
      }
      setError(deleteError instanceof Error ? deleteError.message : "Failed to delete cell");
    }
  };

  const moveCell = async (cellId: number, direction: CellMoveDirection): Promise<void> => {
    if (!canEdit) {
      setError(READ_ONLY_ERROR);
      return;
    }

    const ordered = sortCells(cellsRef.current);
    const sourceIndex = ordered.findIndex((cell) => cell.id === cellId);
    if (sourceIndex === -1) {
      return;
    }

    const targetIndex = direction === "up" ? sourceIndex - 1 : sourceIndex + 1;
    const sourceCell = ordered[sourceIndex];
    const targetCell = ordered[targetIndex];
    if (!sourceCell || !targetCell) {
      return;
    }

    const swappedSource = { ...sourceCell, order_index: targetCell.order_index };
    const swappedTarget = { ...targetCell, order_index: sourceCell.order_index };
    setCells((current) =>
      sortCells(
        current.map((cell) => {
          if (cell.id === swappedSource.id) {
            return swappedSource;
          }
          if (cell.id === swappedTarget.id) {
            return swappedTarget;
          }
          return cell;
        }),
      ),
    );

    try {
      const [updatedSource, updatedTarget] = await Promise.all([
        updateCellRequest(sourceCell.id, { order_index: targetCell.order_index }),
        updateCellRequest(targetCell.id, { order_index: sourceCell.order_index }),
      ]);

      setCells((current) =>
        sortCells(
          current.map((cell) => {
            if (cell.id === updatedSource.id) {
              return updatedSource;
            }
            if (cell.id === updatedTarget.id) {
              return updatedTarget;
            }
            return cell;
          }),
        ),
      );

      publishEvent("reorder_cells", {
        updates: [
          { cell_id: updatedSource.id, order_index: updatedSource.order_index },
          { cell_id: updatedTarget.id, order_index: updatedTarget.order_index },
        ],
      });
      setError(null);
    } catch (moveError) {
      setCells((current) =>
        sortCells(
          current.map((cell) => {
            if (cell.id === swappedSource.id && cell.order_index === swappedSource.order_index) {
              return { ...cell, order_index: sourceCell.order_index };
            }
            if (cell.id === swappedTarget.id && cell.order_index === swappedTarget.order_index) {
              return { ...cell, order_index: targetCell.order_index };
            }
            return cell;
          }),
        ),
      );
      setError(moveError instanceof Error ? moveError.message : "Failed to reorder cells");
    }
  };

  const runCell = async (cellId: number, payload: RunCellPayload): Promise<void> => {
    if (notebookId === null) {
      return;
    }
    if (!canEdit) {
      setError(READ_ONLY_ERROR);
      return;
    }

    const previousCell = cellsRef.current.find((cell) => cell.id === cellId) ?? null;
    setCells((current) => {
      return sortCells(
        current.map((cell) =>
          cell.id === cellId
            ? {
                ...cell,
                source: payload.source,
                language: payload.language,
                execution_status: "running",
                output: null,
              }
            : cell,
        ),
      );
    });

    try {
      const executedCell = await runCellRequest(cellId, payload);
      setCells((current) => sortCells(current.map((cell) => (cell.id === cellId ? executedCell : cell))));
      publishEvent("update_cell", {
        cell_id: executedCell.id,
        fields: ["source", "output", "execution_status"],
      });
      setError(null);
    } catch (runError) {
      if (previousCell !== null) {
        setCells((current) =>
          sortCells(
            current.map((cell) => {
              if (cell.id !== cellId) {
                return cell;
              }
              return rollbackCellPatch(cell, previousCell, {
                source: payload.source,
                language: payload.language,
                execution_status: "running",
                output: null,
              });
            }),
          ),
        );
      }
      setError(runError instanceof Error ? runError.message : "Failed to run cell");
    }
  };

  const addCellByType = async (type: CellType): Promise<void> => {
    const maxOrder = cells.reduce((acc, cell) => Math.max(acc, cell.order_index), -1);
    const language = type === "markdown" ? "markdown" : "python";

    await createCell({
      order_index: maxOrder + 1,
      type,
      language,
      source: type === "markdown" ? "# New markdown cell" : "print('hello world')",
    });
  };

  return {
    cells,
    isLoading,
    error,
    loadCells,
    createCell,
    addCellByType,
    updateCell,
    deleteCell,
    moveCell,
    runCell,
  };
};
