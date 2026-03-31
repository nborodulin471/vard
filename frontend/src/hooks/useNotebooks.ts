import { useCallback, useEffect, useMemo, useState } from "react";
import { createNotebookRequest, importNotebookRequest, listProjectNotebooks } from "../api/notebooksApi";
import type { Notebook } from "../types/ide";
import type { AppNotebookDocument, NotebookImportResponse } from "../types/notebookTransfer";

interface UseNotebooksResult {
  notebooks: Notebook[];
  isLoading: boolean;
  error: string | null;
  loadNotebooks: () => Promise<void>;
  createNotebook: (title: string) => Promise<Notebook | null>;
  importNotebook: (payload: AppNotebookDocument) => Promise<NotebookImportResponse | null>;
}

const buildTemporaryNotebook = (projectId: number, title: string): Notebook => {
  const now = new Date().toISOString();
  return {
    id: -Date.now(),
    project_id: projectId,
    title,
    created_at: now,
    updated_at: now,
  };
};

export const useNotebooks = (projectId: number | null): UseNotebooksResult => {
  const [notebooks, setNotebooks] = useState<Notebook[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadNotebooks = useCallback(async (): Promise<void> => {
    if (projectId === null) {
      setNotebooks([]);
      setError(null);
      setIsLoading(false);
      return;
    }

    setIsLoading(true);
    try {
      const data = await listProjectNotebooks(projectId);
      setNotebooks(data);
      setError(null);
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Failed to load notebooks");
    } finally {
      setIsLoading(false);
    }
  }, [projectId]);

  useEffect(() => {
    void loadNotebooks();
  }, [loadNotebooks]);

  const createNotebook = useCallback(
    async (title: string): Promise<Notebook | null> => {
      if (projectId === null) {
        return null;
      }

      const tempNotebook = buildTemporaryNotebook(projectId, title);
      setNotebooks((prev) => [tempNotebook, ...prev]);

      try {
        const createdNotebook = await createNotebookRequest(projectId, { title });
        setNotebooks((prev) =>
          prev.map((notebook) => (notebook.id === tempNotebook.id ? createdNotebook : notebook)),
        );
        setError(null);
        return createdNotebook;
      } catch (createError) {
        // Rollback optimistic row on create failure.
        setNotebooks((prev) => prev.filter((notebook) => notebook.id !== tempNotebook.id));
        setError(createError instanceof Error ? createError.message : "Failed to create notebook");
        return null;
      }
    },
    [projectId],
  );

  const importNotebook = useCallback(
    async (payload: AppNotebookDocument): Promise<NotebookImportResponse | null> => {
      if (projectId === null) {
        return null;
      }

      try {
        const response = await importNotebookRequest(projectId, payload);
        setNotebooks((prev) => {
          const withoutImported = prev.filter((notebook) => notebook.id !== response.notebook.id);
          return [response.notebook, ...withoutImported];
        });
        setError(null);
        return response;
      } catch (importError) {
        setError(importError instanceof Error ? importError.message : "Failed to import notebook");
        return null;
      }
    },
    [projectId],
  );

  return useMemo(
    () => ({
      notebooks,
      isLoading,
      error,
      loadNotebooks,
      createNotebook,
      importNotebook,
    }),
    [notebooks, isLoading, error, loadNotebooks, createNotebook, importNotebook],
  );
};
