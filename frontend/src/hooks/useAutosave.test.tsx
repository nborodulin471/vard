import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useAutosave } from "./useAutosave";

const flushPromises = async (): Promise<void> => {
  await Promise.resolve();
  await Promise.resolve();
};

describe("useAutosave", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.runOnlyPendingTimers();
    vi.useRealTimers();
  });

  it("debounces rapid edits into a single save", async () => {
    const persisted = new Map([[1, "start"]]);
    const live = new Map([[1, "start"]]);
    const persistSource = vi.fn(async (cellId: number, source: string) => {
      persisted.set(cellId, source);
    });

    const { result } = renderHook(() =>
      useAutosave({
        enabled: true,
        debounceMs: 300,
        getPersistedSource: (cellId) => persisted.get(cellId),
        getLiveSource: (cellId) => live.get(cellId),
        persistSource,
      }),
    );

    act(() => {
      live.set(1, "draft 1");
      result.current.queueCellSource(1, "draft 1");
      live.set(1, "draft 2");
      result.current.queueCellSource(1, "draft 2");
      vi.advanceTimersByTime(299);
    });

    expect(persistSource).not.toHaveBeenCalled();

    await act(async () => {
      vi.advanceTimersByTime(1);
      await flushPromises();
    });

    expect(persistSource).toHaveBeenCalledTimes(1);
    expect(persistSource).toHaveBeenCalledWith(1, "draft 2");
    expect(result.current.status).toBe("saved");
    expect(result.current.error).toBeNull();
  });

  it("saveNow persists immediately without waiting for debounce", async () => {
    const persisted = new Map([[2, "old"]]);
    const live = new Map([[2, "new"]]);
    const persistSource = vi.fn(async (cellId: number, source: string) => {
      persisted.set(cellId, source);
    });

    const { result } = renderHook(() =>
      useAutosave({
        enabled: true,
        debounceMs: 500,
        getPersistedSource: (cellId) => persisted.get(cellId),
        getLiveSource: (cellId) => live.get(cellId),
        persistSource,
      }),
    );

    await act(async () => {
      await result.current.saveNow(2, "new");
      await flushPromises();
    });

    expect(persistSource).toHaveBeenCalledTimes(1);
    expect(persistSource).toHaveBeenCalledWith(2, "new");
    expect(result.current.status).toBe("saved");
  });

  it("reports error state when autosave request fails", async () => {
    const persisted = new Map([[3, "before"]]);
    const live = new Map([[3, "after"]]);
    const persistSource = vi.fn(async () => {
      throw new Error("Autosave failed");
    });

    const { result } = renderHook(() =>
      useAutosave({
        enabled: true,
        debounceMs: 200,
        getPersistedSource: (cellId) => persisted.get(cellId),
        getLiveSource: (cellId) => live.get(cellId),
        persistSource,
      }),
    );

    act(() => {
      result.current.queueCellSource(3, "after");
      vi.advanceTimersByTime(200);
    });

    await act(async () => {
      await flushPromises();
    });

    expect(persistSource).toHaveBeenCalledTimes(1);
    expect(result.current.status).toBe("error");
    expect(result.current.error).toBe("Autosave failed");
  });
});
