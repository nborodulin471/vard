import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { editor } from "monaco-editor";
import { MonacoBinding } from "y-monaco";
import { WebsocketProvider } from "y-websocket";
import * as Y from "yjs";
import { env } from "../config/env";
import { collaborationPalette, vardColors } from "../theme/colors";
import type { CollaborationUser, MarkdownRemoteCursor, NotebookCollaboration } from "../types/collaboration";

const USER_COLORS = collaborationPalette;
const COLLABORATION_UNAVAILABLE_ERROR = "Realtime collaboration is temporarily unavailable.";

const buildClientId = (): string => {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `user-${Date.now()}-${Math.floor(Math.random() * 1_000_000)}`;
};

const buildLocalUser = (displayName?: string | null): CollaborationUser => {
  const clientId = buildClientId();
  const suffix = clientId.slice(-4);
  const colorIndex = Math.abs(clientId.split("").reduce((acc, char) => acc + char.charCodeAt(0), 0)) % USER_COLORS.length;
  return {
    clientId,
    name: displayName && displayName.trim().length > 0 ? displayName.trim() : `User ${suffix}`,
    color: USER_COLORS[colorIndex] ?? vardColors.vardBlue,
  };
};

const buildYjsServerUrl = (): string => {
  const normalizedBase = env.wsBaseUrl.endsWith("/") ? env.wsBaseUrl.slice(0, -1) : env.wsBaseUrl;
  return `${normalizedBase}/yjs`;
};

const escapeCssContent = (value: string): string => {
  return value.replace(/\\/g, "\\\\").replace(/"/g, '\\"');
};

const parseUser = (value: unknown): CollaborationUser | null => {
  if (!value || typeof value !== "object") {
    return null;
  }

  const candidate = value as Partial<CollaborationUser>;
  if (typeof candidate.clientId !== "string" || typeof candidate.name !== "string" || typeof candidate.color !== "string") {
    return null;
  }

  return {
    clientId: candidate.clientId,
    name: candidate.name,
    color: candidate.color,
  };
};

const parseCursor = (value: unknown): { cellId: number; anchor: number; head: number } | null => {
  if (!value || typeof value !== "object") {
    return null;
  }

  const cursor = value as { cell_id?: unknown; anchor?: unknown; head?: unknown };
  if (typeof cursor.cell_id !== "number" || typeof cursor.anchor !== "number" || typeof cursor.head !== "number") {
    return null;
  }

  return {
    cellId: cursor.cell_id,
    anchor: cursor.anchor,
    head: cursor.head,
  };
};

const buildDisabledCollaboration = (): NotebookCollaboration => {
  const noop = () => {};
  return {
    enabled: false,
    isConnected: false,
    collaborators: [],
    error: null,
    bindMonaco: () => noop,
    getCellSource: (_cellId, fallbackSource) => fallbackSource,
    setCellSource: () => {},
    observeCellSource: (_cellId, fallbackSource, onChange) => {
      onChange(fallbackSource);
      return noop;
    },
    updateMarkdownCursor: () => {},
    clearMarkdownCursor: () => {},
    getMarkdownCursors: () => [],
  };
};

export const useNotebookYjs = (
  notebookId: number | null,
  token: string | null,
  enabled: boolean,
  displayName?: string | null,
): NotebookCollaboration => {
  const localUserRef = useRef<CollaborationUser>(buildLocalUser(displayName));
  const docRef = useRef<Y.Doc | null>(null);
  const providerRef = useRef<WebsocketProvider | null>(null);
  const initializedCellIdsRef = useRef<Set<number>>(new Set());
  const cursorStyleRef = useRef<HTMLStyleElement | null>(null);

  const [isConnected, setIsConnected] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [collaborators, setCollaborators] = useState<CollaborationUser[]>([]);
  const [markdownCursorsByCell, setMarkdownCursorsByCell] = useState<Record<number, MarkdownRemoteCursor[]>>({});

  useEffect(() => {
    if (!displayName || !displayName.trim()) {
      return;
    }

    localUserRef.current = {
      ...localUserRef.current,
      name: displayName.trim(),
    };
    providerRef.current?.awareness.setLocalStateField("user", localUserRef.current);
  }, [displayName]);

  const getCellText = useCallback((cellId: number, fallbackSource: string): Y.Text | null => {
    const doc = docRef.current;
    if (doc === null) {
      return null;
    }

    const yText = doc.getText(`cell:${cellId}:source`);
    // Bootstrap from backend source only once per cell per Y.Doc lifecycle.
    // Without this guard, an intentionally cleared cell (empty string) gets restored from stale fallback source.
    const initializedCellIds = initializedCellIdsRef.current;
    if (!initializedCellIds.has(cellId)) {
      if (yText.length === 0 && fallbackSource.length > 0) {
        yText.insert(0, fallbackSource);
      }
      initializedCellIds.add(cellId);
    }
    return yText;
  }, []);

  const refreshAwarenessState = useCallback(() => {
    const provider = providerRef.current;
    if (provider === null) {
      return;
    }

    const usersById = new Map<string, CollaborationUser>();
    const remoteMarkdownCursors: Record<number, MarkdownRemoteCursor[]> = {};
    const cursorStyles: string[] = [];

    provider.awareness.getStates().forEach((stateValue, awarenessClientId) => {
      const state = stateValue as Record<string, unknown>;
      const user = parseUser(state.user);
      if (user === null) {
        return;
      }

      usersById.set(user.clientId, user);
      cursorStyles.push(`
        .yRemoteSelection-${awarenessClientId} {
          background-color: ${user.color}33;
        }
        .yRemoteSelectionHead-${awarenessClientId} {
          border-left: 2px solid ${user.color};
          border-top: 2px solid ${user.color};
          border-bottom: 2px solid ${user.color};
          position: relative;
        }
        .yRemoteSelectionHead-${awarenessClientId}::after {
          content: "${escapeCssContent(user.name)}";
          position: absolute;
          top: 1.1em;
          left: -2px;
          background: ${user.color};
          color: var(--color-surface-default, #FFFFFF);
          font-size: var(--font-size-xs, 12px);
          font-weight: 600;
          padding: 2px 4px;
          border-radius: var(--radius-sm, 12px);
          white-space: nowrap;
          z-index: 2;
          pointer-events: none;
        }
      `);
      const cursor = parseCursor(state.cursor);
      if (cursor === null || user.clientId === localUserRef.current.clientId) {
        return;
      }

      const item: MarkdownRemoteCursor = {
        clientId: user.clientId,
        name: user.name,
        color: user.color,
        anchor: cursor.anchor,
        head: cursor.head,
      };

      const list = remoteMarkdownCursors[cursor.cellId] ?? [];
      list.push(item);
      remoteMarkdownCursors[cursor.cellId] = list;
    });

    if (typeof document !== "undefined") {
      if (cursorStyleRef.current === null) {
        const styleElement = document.createElement("style");
        styleElement.setAttribute("data-yjs-cursors", "true");
        document.head.appendChild(styleElement);
        cursorStyleRef.current = styleElement;
      }
      cursorStyleRef.current.textContent = cursorStyles.join("\n");
    }

    setCollaborators(Array.from(usersById.values()));
    setMarkdownCursorsByCell(remoteMarkdownCursors);
  }, []);

  useEffect(() => {
    if (notebookId === null || !token || !enabled) {
      providerRef.current?.destroy();
      docRef.current?.destroy();
      providerRef.current = null;
      docRef.current = null;
      initializedCellIdsRef.current.clear();
      setIsConnected(false);
      setError(null);
      setCollaborators([]);
      setMarkdownCursorsByCell({});
      cursorStyleRef.current?.remove();
      cursorStyleRef.current = null;
      return;
    }

    const doc = new Y.Doc();
    const provider = new WebsocketProvider(buildYjsServerUrl(), `notebook-${notebookId}`, doc, {
      params: { token },
    });
    docRef.current = doc;
    providerRef.current = provider;
    initializedCellIdsRef.current.clear();
    setError(null);

    provider.awareness.setLocalStateField("user", localUserRef.current);

    const onStatus = (event: { status: string }) => {
      const connected = event.status === "connected";
      setIsConnected(connected);
      setError(connected ? null : COLLABORATION_UNAVAILABLE_ERROR);
    };

    const onAwarenessChange = () => {
      refreshAwarenessState();
    };

    provider.on("status", onStatus);
    provider.awareness.on("change", onAwarenessChange);
    refreshAwarenessState();

    return () => {
      provider.awareness.off("change", onAwarenessChange);
      provider.off("status", onStatus);
      provider.destroy();
      doc.destroy();
      if (providerRef.current === provider) {
        providerRef.current = null;
      }
      if (docRef.current === doc) {
        docRef.current = null;
      }
      initializedCellIdsRef.current.clear();
      cursorStyleRef.current?.remove();
      cursorStyleRef.current = null;
    };
  }, [notebookId, token, enabled, refreshAwarenessState]);

  const getCellSource = useCallback(
    (cellId: number, fallbackSource: string): string => {
      const yText = getCellText(cellId, fallbackSource);
      return yText ? yText.toString() : fallbackSource;
    },
    [getCellText],
  );

  const setCellSource = useCallback(
    (cellId: number, nextSource: string, fallbackSource = "") => {
      const yText = getCellText(cellId, fallbackSource);
      if (yText === null) {
        return;
      }

      if (yText.toString() === nextSource) {
        return;
      }

      yText.doc?.transact(() => {
        yText.delete(0, yText.length);
        yText.insert(0, nextSource);
      }, "local-cell-source-change");
    },
    [getCellText],
  );

  const observeCellSource = useCallback(
    (cellId: number, fallbackSource: string, onChange: (nextSource: string) => void): (() => void) => {
      const yText = getCellText(cellId, fallbackSource);
      if (yText === null) {
        onChange(fallbackSource);
        return () => {};
      }

      const observer = () => {
        onChange(yText.toString());
      };

      yText.observe(observer);
      onChange(yText.toString());
      return () => {
        yText.unobserve(observer);
      };
    },
    [getCellText],
  );

  const bindMonaco = useCallback(
    (cellId: number, editorInstance: editor.IStandaloneCodeEditor, initialSource: string): (() => void) => {
      const provider = providerRef.current;
      const model = editorInstance.getModel();
      if (provider === null || model === null) {
        return () => {};
      }

      const yText = getCellText(cellId, initialSource);
      if (yText === null) {
        return () => {};
      }

      const binding = new MonacoBinding(yText, model, new Set([editorInstance]), provider.awareness);
      return () => {
        binding.destroy();
      };
    },
    [getCellText],
  );

  const updateMarkdownCursor = useCallback((cellId: number, anchor: number, head: number) => {
    providerRef.current?.awareness.setLocalStateField("cursor", {
      cell_id: cellId,
      anchor,
      head,
    });
  }, []);

  const clearMarkdownCursor = useCallback(() => {
    providerRef.current?.awareness.setLocalStateField("cursor", null);
  }, []);

  const getMarkdownCursors = useCallback(
    (cellId: number): MarkdownRemoteCursor[] => {
      return markdownCursorsByCell[cellId] ?? [];
    },
    [markdownCursorsByCell],
  );

  return useMemo<NotebookCollaboration>(() => {
    if (notebookId === null || !enabled || !token) {
      return buildDisabledCollaboration();
    }

    return {
      enabled: true,
      isConnected,
      collaborators,
      error,
      bindMonaco,
      getCellSource,
      setCellSource,
      observeCellSource,
      updateMarkdownCursor,
      clearMarkdownCursor,
      getMarkdownCursors,
    };
  }, [
    notebookId,
    enabled,
    token,
    isConnected,
    collaborators,
    error,
    bindMonaco,
    getCellSource,
    setCellSource,
    observeCellSource,
    updateMarkdownCursor,
    clearMarkdownCursor,
    getMarkdownCursors,
  ]);
};
