import { act, renderHook, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useNotebookRealtime } from "./useNotebookRealtime";

class MockWebSocket {
  static CONNECTING = 0;
  static OPEN = 1;
  static CLOSING = 2;
  static CLOSED = 3;

  static instances: MockWebSocket[] = [];

  readonly url: string;
  readyState = MockWebSocket.CONNECTING;
  onopen: ((event: Event) => void) | null = null;
  onmessage: ((event: MessageEvent) => void) | null = null;
  onerror: ((event: Event) => void) | null = null;
  onclose: ((event: CloseEvent) => void) | null = null;
  send = vi.fn();
  close = vi.fn(() => {
    this.readyState = MockWebSocket.CLOSED;
    this.onclose?.({} as CloseEvent);
  });

  constructor(url: string) {
    this.url = url;
    MockWebSocket.instances.push(this);
  }

  emitOpen(): void {
    this.readyState = MockWebSocket.OPEN;
    this.onopen?.(new Event("open"));
  }

  emitMessage(data: string): void {
    this.onmessage?.({ data } as MessageEvent);
  }

  emitError(): void {
    this.onerror?.(new Event("error"));
  }

  static reset(): void {
    MockWebSocket.instances = [];
  }
}

const getLastSocket = (): MockWebSocket => {
  const socket = MockWebSocket.instances[0];
  if (!socket) {
    throw new Error("MockWebSocket instance was not created.");
  }

  return socket;
};

describe("useNotebookRealtime", () => {
  const originalWebSocket = globalThis.WebSocket;

  beforeEach(() => {
    MockWebSocket.reset();
    globalThis.WebSocket = MockWebSocket as unknown as typeof WebSocket;
  });

  afterEach(() => {
    globalThis.WebSocket = originalWebSocket;
  });

  it("connects to notebook websocket, sends events, and stores last cell event", async () => {
    const { result } = renderHook(() => useNotebookRealtime(12, "secret"));

    const socket = getLastSocket();
    expect(socket.url).toContain("/notebooks/12?client_id=");
    expect(socket.url).toContain("token=secret");
    expect(result.current.sendEvent("update_cell", { cell_id: 1 })).toBe(false);

    act(() => {
      socket.emitOpen();
    });

    expect(result.current.isConnected).toBe(true);

    act(() => {
      socket.emitMessage(
        JSON.stringify({
          type: "cell_event",
          notebook_id: 12,
          event: "update_cell",
          payload: { cell_id: 1 },
          source_client_id: "other-client",
          server_ts: "2026-03-29T12:00:00Z",
        }),
      );
    });

    expect(result.current.lastEvent).toMatchObject({
      notebook_id: 12,
      event: "update_cell",
      payload: { cell_id: 1 },
    });

    expect(result.current.sendEvent("delete_cell", { cell_id: 1 })).toBe(true);
    expect(socket.send).toHaveBeenCalledWith(
      JSON.stringify({
        type: "cell_event",
        event: "delete_cell",
        payload: { cell_id: 1 },
      }),
    );
  });

  it("ignores malformed payloads and reports invalid JSON safely", async () => {
    const { result } = renderHook(() => useNotebookRealtime(15, "secret"));
    const socket = getLastSocket();

    act(() => {
      socket.emitOpen();
      socket.emitMessage(JSON.stringify({ type: "error" }));
    });

    expect(result.current.error).toBeNull();

    act(() => {
      socket.emitMessage("{");
    });

    expect(result.current.error).toBe("Failed to parse realtime message.");

    act(() => {
      socket.emitError();
    });

    expect(result.current.error).toBe("Realtime connection error.");
  });

  it("clears stale lastEvent when notebook is deselected", async () => {
    const { result, rerender } = renderHook(
      ({ notebookId, token }) => useNotebookRealtime(notebookId, token),
      {
        initialProps: { notebookId: 21 as number | null, token: "secret" as string | null },
      },
    );

    const socket = getLastSocket();
    act(() => {
      socket.emitOpen();
      socket.emitMessage(
        JSON.stringify({
          type: "cell_event",
          notebook_id: 21,
          event: "create_cell",
          payload: { cell_id: 10 },
          source_client_id: "other-client",
          server_ts: "2026-03-29T12:00:00Z",
        }),
      );
    });

    await waitFor(() => {
      expect(result.current.lastEvent?.event).toBe("create_cell");
    });

    rerender({ notebookId: null, token: "secret" });

    await waitFor(() => {
      expect(result.current.lastEvent).toBeNull();
    });
    expect(result.current.isConnected).toBe(false);
    expect(socket.close).toHaveBeenCalled();
  });
});
