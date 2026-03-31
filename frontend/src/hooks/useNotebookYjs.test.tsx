import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const {
  FakeDoc,
  FakeMonacoBinding,
  FakeWebsocketProvider,
} = vi.hoisted(() => {
  class FakeYText {
    value = "";
    observers = new Set<() => void>();
    doc: { transact: (callback: () => void, origin?: string) => void };

    constructor() {
      this.doc = {
        transact: (callback: () => void) => {
          callback();
        },
      };
    }

    get length(): number {
      return this.value.length;
    }

    insert(index: number, text: string): void {
      this.value = `${this.value.slice(0, index)}${text}${this.value.slice(index)}`;
      this.emit();
    }

    delete(index: number, length: number): void {
      this.value = `${this.value.slice(0, index)}${this.value.slice(index + length)}`;
      this.emit();
    }

    observe(callback: () => void): void {
      this.observers.add(callback);
    }

    unobserve(callback: () => void): void {
      this.observers.delete(callback);
    }

    toString(): string {
      return this.value;
    }

    private emit(): void {
      this.observers.forEach((callback) => callback());
    }
  }

  class FakeDoc {
    static instances: FakeDoc[] = [];

    texts = new Map<string, FakeYText>();
    destroy = vi.fn();

    constructor() {
      FakeDoc.instances.push(this);
    }

    getText(name: string): FakeYText {
      const existing = this.texts.get(name);
      if (existing) {
        return existing;
      }

      const next = new FakeYText();
      this.texts.set(name, next);
      return next;
    }

    static reset(): void {
      FakeDoc.instances = [];
    }
  }

  class FakeAwareness {
    states = new Map<number, Record<string, unknown>>();
    handlers = new Set<() => void>();

    setLocalStateField(field: string, value: unknown): void {
      const current = this.states.get(1) ?? {};
      this.states.set(1, {
        ...current,
        [field]: value,
      });
      this.emitChange();
    }

    getStates(): Map<number, Record<string, unknown>> {
      return this.states;
    }

    on(eventName: "change", handler: () => void): void {
      if (eventName === "change") {
        this.handlers.add(handler);
      }
    }

    off(eventName: "change", handler: () => void): void {
      if (eventName === "change") {
        this.handlers.delete(handler);
      }
    }

    emitChange(): void {
      this.handlers.forEach((handler) => handler());
    }
  }

  class FakeWebsocketProvider {
    static instances: FakeWebsocketProvider[] = [];

    awareness = new FakeAwareness();
    statusHandlers = new Set<(event: { status: string }) => void>();
    destroy = vi.fn();

    constructor(
      public url: string,
      public room: string,
      public doc: FakeDoc,
      public options: { params: { token: string } },
    ) {
      FakeWebsocketProvider.instances.push(this);
    }

    on(eventName: "status", handler: (event: { status: string }) => void): void {
      if (eventName === "status") {
        this.statusHandlers.add(handler);
      }
    }

    off(eventName: "status", handler: (event: { status: string }) => void): void {
      if (eventName === "status") {
        this.statusHandlers.delete(handler);
      }
    }

    emitStatus(status: string): void {
      this.statusHandlers.forEach((handler) => handler({ status }));
    }

    static reset(): void {
      FakeWebsocketProvider.instances = [];
    }
  }

  class FakeMonacoBinding {
    static instances: FakeMonacoBinding[] = [];

    destroy = vi.fn();

    constructor(
      public yText: unknown,
      public model: unknown,
      public editors: Set<unknown>,
      public awareness: unknown,
    ) {
      FakeMonacoBinding.instances.push(this);
    }

    static reset(): void {
      FakeMonacoBinding.instances = [];
    }
  }

  return {
    FakeDoc,
    FakeMonacoBinding,
    FakeWebsocketProvider,
  };
});

vi.mock("yjs", () => ({
  Doc: FakeDoc,
}));

vi.mock("y-websocket", () => ({
  WebsocketProvider: FakeWebsocketProvider,
}));

vi.mock("y-monaco", () => ({
  MonacoBinding: FakeMonacoBinding,
}));

import { useNotebookYjs } from "./useNotebookYjs";

const getLastProvider = (): InstanceType<typeof FakeWebsocketProvider> => {
  const provider = FakeWebsocketProvider.instances[0];
  if (!provider) {
    throw new Error("FakeWebsocketProvider instance was not created.");
  }

  return provider;
};

describe("useNotebookYjs", () => {
  beforeEach(() => {
    FakeDoc.reset();
    FakeWebsocketProvider.reset();
    FakeMonacoBinding.reset();
    document.head.querySelectorAll("[data-yjs-cursors]").forEach((node) => node.remove());
  });

  it("returns safe fallback collaboration API when disabled", () => {
    const { result } = renderHook(() => useNotebookYjs(null, null, false));

    expect(result.current.enabled).toBe(false);
    expect(result.current.getCellSource(10, "fallback")).toBe("fallback");

    const changes: string[] = [];
    const unsubscribe = result.current.observeCellSource(10, "fallback", (nextSource) => {
      changes.push(nextSource);
    });

    expect(changes).toEqual(["fallback"]);
    expect(result.current.getMarkdownCursors(10)).toEqual([]);
    unsubscribe();
  });

  it("tracks provider status and remote markdown cursors", async () => {
    const { result, unmount } = renderHook(() => useNotebookYjs(25, "secret", true, "Alice"));
    const provider = getLastProvider();

    expect(provider.url).toContain("/yjs");
    expect(provider.room).toBe("notebook-25");
    expect(provider.options).toEqual({ params: { token: "secret" } });

    act(() => {
      provider.emitStatus("connected");
    });

    expect(result.current.isConnected).toBe(true);
    expect(result.current.error).toBeNull();

    act(() => {
      provider.awareness.states.set(2, {
        user: {
          clientId: "remote-2",
          name: "Bob",
          color: "#123456",
        },
        cursor: {
          cell_id: 7,
          anchor: 1,
          head: 4,
        },
      });
      provider.awareness.emitChange();
    });

    expect(result.current.collaborators).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          clientId: "remote-2",
          name: "Bob",
          color: "#123456",
        }),
      ]),
    );
    expect(result.current.getMarkdownCursors(7)).toEqual([
      {
        clientId: "remote-2",
        name: "Bob",
        color: "#123456",
        anchor: 1,
        head: 4,
      },
    ]);
    expect(document.head.querySelector("[data-yjs-cursors]")?.textContent).toContain("Bob");

    act(() => {
      provider.emitStatus("disconnected");
    });

    expect(result.current.isConnected).toBe(false);
    expect(result.current.error).toBe("Realtime collaboration is temporarily unavailable.");

    const doc = FakeDoc.instances[0];
    unmount();

    expect(provider.destroy).toHaveBeenCalled();
    expect(doc?.destroy).toHaveBeenCalled();
    expect(document.head.querySelector("[data-yjs-cursors]")).toBeNull();
  });

  it("bootstraps text from fallback source, syncs updates, and binds Monaco", async () => {
    const { result } = renderHook(() => useNotebookYjs(42, "secret", true, "Alice"));
    const provider = getLastProvider();

    act(() => {
      provider.emitStatus("connected");
    });

    const observedValues: string[] = [];
    const unsubscribe = result.current.observeCellSource(11, "seed", (nextSource) => {
      observedValues.push(nextSource);
    });

    expect(result.current.getCellSource(11, "other")).toBe("seed");
    expect(observedValues).toEqual(["seed"]);

    act(() => {
      result.current.setCellSource(11, "updated", "seed");
    });

    await waitFor(() => {
      expect(result.current.getCellSource(11, "other")).toBe("updated");
    });
    expect(observedValues.at(-1)).toBe("updated");

    const editorInstance = {
      getModel: () => ({ id: "model-1" }),
    };
    const cleanup = result.current.bindMonaco(11, editorInstance as never, "updated");

    expect(FakeMonacoBinding.instances).toHaveLength(1);
    cleanup();
    expect(FakeMonacoBinding.instances[0]?.destroy).toHaveBeenCalled();

    unsubscribe();
  });
});
