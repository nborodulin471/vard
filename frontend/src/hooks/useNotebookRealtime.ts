import { useCallback, useEffect, useRef, useState } from "react";
import { env } from "../config/env";
import type {
  CellEventType,
  NotebookCellEventClientMessage,
  NotebookCellEventServerMessage,
  NotebookJoinAckMessage,
  NotebookRealtimeErrorMessage,
  NotebookRealtimeServerMessage,
} from "../types/realtime";

const buildClientId = (): string => {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `client-${Date.now()}-${Math.floor(Math.random() * 1_000_000)}`;
};

const buildNotebookWsUrl = (notebookId: number, clientId: string): string => {
  const normalizedBase = env.wsBaseUrl.endsWith("/") ? env.wsBaseUrl.slice(0, -1) : env.wsBaseUrl;
  return `${normalizedBase}/notebooks/${notebookId}?client_id=${encodeURIComponent(clientId)}`;
};

const parseServerMessage = (rawMessage: unknown): NotebookRealtimeServerMessage | null => {
  if (!rawMessage || typeof rawMessage !== "object") {
    return null;
  }

  const candidate = rawMessage as Partial<NotebookRealtimeServerMessage>;
  if (candidate.type === "cell_event") {
    const eventMessage = candidate as Partial<NotebookCellEventServerMessage>;
    if (
      typeof eventMessage.notebook_id !== "number" ||
      typeof eventMessage.event !== "string" ||
      typeof eventMessage.source_client_id !== "string" ||
      typeof eventMessage.server_ts !== "string"
    ) {
      return null;
    }
    return eventMessage as NotebookCellEventServerMessage;
  }

  if (candidate.type === "join_ack") {
    const joinAckMessage = candidate as Partial<NotebookJoinAckMessage>;
    if (
      typeof joinAckMessage.notebook_id !== "number" ||
      typeof joinAckMessage.client_id !== "string" ||
      typeof joinAckMessage.server_ts !== "string"
    ) {
      return null;
    }

    return joinAckMessage as NotebookJoinAckMessage;
  }

  if (candidate.type === "error") {
    const errorMessage = candidate as Partial<NotebookRealtimeErrorMessage>;
    if (typeof errorMessage.detail !== "string") {
      return null;
    }

    return errorMessage as NotebookRealtimeErrorMessage;
  }

  return null;
};

interface UseNotebookRealtimeResult {
  clientId: string;
  isConnected: boolean;
  error: string | null;
  lastEvent: NotebookCellEventServerMessage | null;
  sendEvent: (eventType: CellEventType, payload: Record<string, unknown>) => boolean;
}

export const useNotebookRealtime = (notebookId: number | null, token: string | null): UseNotebookRealtimeResult => {
  const clientIdRef = useRef<string>(buildClientId());
  const socketRef = useRef<WebSocket | null>(null);
  const [isConnected, setIsConnected] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastEvent, setLastEvent] = useState<NotebookCellEventServerMessage | null>(null);

  useEffect(() => {
    if (notebookId === null || !token) {
      socketRef.current?.close();
      socketRef.current = null;
      setIsConnected(false);
      setError(null);
      setLastEvent(null);
      return;
    }

    const baseUrl = buildNotebookWsUrl(notebookId, clientIdRef.current);
    const socket = new WebSocket(`${baseUrl}&token=${encodeURIComponent(token)}`);
    socketRef.current = socket;
    setLastEvent(null);

    socket.onopen = () => {
      setIsConnected(true);
      setError(null);
    };

    socket.onmessage = (event) => {
      try {
        const parsed = JSON.parse(event.data) as unknown;
        const message = parseServerMessage(parsed);
        if (message === null) {
          return;
        }

        if (message.type === "cell_event") {
          setLastEvent(message);
        } else if (message.type === "error") {
          setError(message.detail);
        }
      } catch {
        setError("Failed to parse realtime message.");
      }
    };

    socket.onerror = () => {
      setError("Realtime connection error.");
    };

    socket.onclose = () => {
      setIsConnected(false);
    };

    return () => {
      socket.close();
      if (socketRef.current === socket) {
        socketRef.current = null;
      }
    };
  }, [notebookId, token]);

  const sendEvent = useCallback((eventType: CellEventType, payload: Record<string, unknown>): boolean => {
    const socket = socketRef.current;
    if (socket === null || socket.readyState !== WebSocket.OPEN) {
      return false;
    }

    const message: NotebookCellEventClientMessage = {
      type: "cell_event",
      event: eventType,
      payload,
    };

    socket.send(JSON.stringify(message));
    return true;
  }, []);

  return {
    clientId: clientIdRef.current,
    isConnected,
    error,
    lastEvent,
    sendEvent,
  };
};
