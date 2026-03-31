import { useCallback, useEffect, useMemo, useRef, useState } from "react";

type AutosaveStatus = "saving" | "saved" | "error";

interface UseAutosaveOptions {
  enabled: boolean;
  debounceMs?: number;
  getPersistedSource: (cellId: number) => string | undefined;
  getLiveSource?: (cellId: number) => string | undefined;
  persistSource: (cellId: number, source: string) => Promise<void>;
}

interface AutosaveEntry {
  pendingSource: string | null;
  inFlight: boolean;
  timerId: number | null;
  error: string | null;
}

interface UseAutosaveResult {
  status: AutosaveStatus;
  error: string | null;
  lastSavedAt: number | null;
  queueCellSource: (cellId: number, source: string) => void;
  saveNow: (cellId: number, source: string) => Promise<void>;
}

const DEFAULT_DEBOUNCE_MS = 900;

const toErrorMessage = (error: unknown): string => {
  return error instanceof Error ? error.message : "Failed to autosave";
};

export const useAutosave = ({
  enabled,
  debounceMs = DEFAULT_DEBOUNCE_MS,
  getPersistedSource,
  getLiveSource,
  persistSource,
}: UseAutosaveOptions): UseAutosaveResult => {
  const entriesRef = useRef<Map<number, AutosaveEntry>>(new Map());
  const inFlightCountRef = useRef(0);
  const enabledRef = useRef(enabled);
  const debounceMsRef = useRef(debounceMs);
  const getPersistedSourceRef = useRef(getPersistedSource);
  const getLiveSourceRef = useRef(getLiveSource);
  const persistSourceRef = useRef(persistSource);
  const errorRef = useRef<string | null>(null);

  const [status, setStatus] = useState<AutosaveStatus>("saved");
  const [error, setError] = useState<string | null>(null);
  const [lastSavedAt, setLastSavedAt] = useState<number | null>(null);

  useEffect(() => {
    enabledRef.current = enabled;
  }, [enabled]);

  useEffect(() => {
    debounceMsRef.current = debounceMs;
  }, [debounceMs]);

  useEffect(() => {
    getPersistedSourceRef.current = getPersistedSource;
  }, [getPersistedSource]);

  useEffect(() => {
    getLiveSourceRef.current = getLiveSource;
  }, [getLiveSource]);

  useEffect(() => {
    persistSourceRef.current = persistSource;
  }, [persistSource]);

  const hasPendingWork = useCallback((): boolean => {
    if (inFlightCountRef.current > 0) {
      return true;
    }
    for (const entry of entriesRef.current.values()) {
      if (entry.pendingSource !== null || entry.timerId !== null || entry.inFlight) {
        return true;
      }
    }
    return false;
  }, []);

  const clearEntryTimer = useCallback((entry: AutosaveEntry): void => {
    if (entry.timerId !== null) {
      window.clearTimeout(entry.timerId);
      entry.timerId = null;
    }
  }, []);

  const cleanupEntryIfIdle = useCallback(
    (cellId: number): void => {
      const entry = entriesRef.current.get(cellId);
      if (!entry) {
        return;
      }
      if (entry.inFlight || entry.timerId !== null || entry.pendingSource !== null) {
        return;
      }
      entriesRef.current.delete(cellId);
    },
    [],
  );

  const syncStatus = useCallback(() => {
    if (hasPendingWork()) {
      setStatus("saving");
      return;
    }
    if (errorRef.current) {
      setStatus("error");
      return;
    }
    setStatus("saved");
  }, [hasPendingWork]);

  const runPersist = useCallback(
    async (cellId: number): Promise<void> => {
      const entry = entriesRef.current.get(cellId);
      if (!entry || entry.inFlight || !enabledRef.current) {
        return;
      }

      clearEntryTimer(entry);

      const persistedSource = getPersistedSourceRef.current(cellId);
      const liveSource = getLiveSourceRef.current?.(cellId);
      const candidateSource = liveSource ?? entry.pendingSource;

      if (candidateSource === null || candidateSource === undefined) {
        entry.pendingSource = null;
        cleanupEntryIfIdle(cellId);
        syncStatus();
        return;
      }

      if (persistedSource !== undefined && candidateSource === persistedSource) {
        entry.pendingSource = null;
        entry.error = null;
        cleanupEntryIfIdle(cellId);
        syncStatus();
        return;
      }

      entry.pendingSource = candidateSource;
      entry.inFlight = true;
      inFlightCountRef.current += 1;
      syncStatus();

      try {
        await persistSourceRef.current(cellId, candidateSource);

        entry.inFlight = false;
        inFlightCountRef.current -= 1;
        entry.error = null;
        errorRef.current = null;
        setError(null);
        setLastSavedAt(Date.now());

        const latestLiveSource = getLiveSourceRef.current?.(cellId) ?? entry.pendingSource;
        const latestPersistedSource = getPersistedSourceRef.current(cellId);
        if (
          latestLiveSource !== null &&
          latestLiveSource !== undefined &&
          latestPersistedSource !== undefined &&
          latestLiveSource !== latestPersistedSource
        ) {
          // Source changed while request was in flight. Re-schedule with the freshest value.
          entry.pendingSource = latestLiveSource;
          entry.timerId = window.setTimeout(() => {
            void runPersist(cellId);
          }, debounceMsRef.current);
        } else {
          entry.pendingSource = null;
          cleanupEntryIfIdle(cellId);
        }
      } catch (persistError) {
        entry.inFlight = false;
        inFlightCountRef.current -= 1;
        // После ошибки показываем явный error-state, а не бесконечное "saving".
        entry.pendingSource = null;
        entry.error = toErrorMessage(persistError);
        errorRef.current = entry.error;
        setError(entry.error);
      }

      syncStatus();
    },
    [cleanupEntryIfIdle, clearEntryTimer, syncStatus],
  );

  const queueCellSource = useCallback(
    (cellId: number, source: string): void => {
      if (!enabledRef.current) {
        return;
      }

      const persistedSource = getPersistedSourceRef.current(cellId);
      const entry = entriesRef.current.get(cellId) ?? {
        pendingSource: null,
        inFlight: false,
        timerId: null,
        error: null,
      };
      entriesRef.current.set(cellId, entry);

      if (persistedSource !== undefined && source === persistedSource && !entry.inFlight) {
        entry.pendingSource = null;
        entry.error = null;
        clearEntryTimer(entry);
        cleanupEntryIfIdle(cellId);
        syncStatus();
        return;
      }

      entry.pendingSource = source;
      entry.error = null;
      errorRef.current = null;
      setError(null);
      clearEntryTimer(entry);

      // Debounce batches rapid edits into a single API update.
      entry.timerId = window.setTimeout(() => {
        void runPersist(cellId);
      }, debounceMsRef.current);

      syncStatus();
    },
    [cleanupEntryIfIdle, clearEntryTimer, runPersist, syncStatus],
  );

  const saveNow = useCallback(
    async (cellId: number, source: string): Promise<void> => {
      if (!enabledRef.current) {
        return;
      }

      const entry = entriesRef.current.get(cellId) ?? {
        pendingSource: null,
        inFlight: false,
        timerId: null,
        error: null,
      };
      entriesRef.current.set(cellId, entry);
      entry.pendingSource = source;
      entry.error = null;
      errorRef.current = null;
      setError(null);
      clearEntryTimer(entry);
      await runPersist(cellId);
    },
    [clearEntryTimer, runPersist],
  );

  useEffect(() => {
    if (enabled) {
      return;
    }

    for (const entry of entriesRef.current.values()) {
      clearEntryTimer(entry);
    }
    entriesRef.current.clear();
    inFlightCountRef.current = 0;
    setError(null);
    errorRef.current = null;
    setStatus("saved");
  }, [enabled, clearEntryTimer]);

  useEffect(() => {
    return () => {
      for (const entry of entriesRef.current.values()) {
        clearEntryTimer(entry);
      }
      entriesRef.current.clear();
    };
  }, [clearEntryTimer]);

  return useMemo(
    () => ({
      status,
      error,
      lastSavedAt,
      queueCellSource,
      saveNow,
    }),
    [status, error, lastSavedAt, queueCellSource, saveNow],
  );
};
