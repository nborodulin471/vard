import { useCallback, useEffect, useMemo, useState } from "react";
import { deleteCsvImportRequest, importCsvToDatabaseRequest, listCsvImportsRequest } from "../api/schemaApi";
import type { CsvImportItem, CsvImportResponse } from "../types/schema";

interface UseCsvImportsResult {
  csvImports: CsvImportItem[];
  isLoading: boolean;
  isImporting: boolean;
  deletingCsvTableNames: string[];
  error: string | null;
  loadCsvImports: () => Promise<void>;
  importCsv: (file: File) => Promise<CsvImportResponse | null>;
  deleteCsvImport: (tableName: string) => Promise<boolean>;
}

const toErrorMessage = (error: unknown, fallbackMessage: string): string => {
  return error instanceof Error ? error.message : fallbackMessage;
};

export const useCsvImports = (): UseCsvImportsResult => {
  const [csvImports, setCsvImports] = useState<CsvImportItem[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isImporting, setIsImporting] = useState(false);
  const [deletingCsvTableNames, setDeletingCsvTableNames] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);

  const loadCsvImports = useCallback(async (): Promise<void> => {
    setIsLoading(true);
    try {
      const response = await listCsvImportsRequest();
      setCsvImports(response.imports);
      setError(null);
    } catch (loadError) {
      setError(toErrorMessage(loadError, "Failed to load CSV imports"));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadCsvImports();
  }, [loadCsvImports]);

  const importCsv = useCallback(
    async (file: File): Promise<CsvImportResponse | null> => {
      setIsImporting(true);
      try {
        const response = await importCsvToDatabaseRequest(file);
        await loadCsvImports();
        setError(null);
        return response;
      } catch (importError) {
        setError(toErrorMessage(importError, "Failed to import CSV"));
        return null;
      } finally {
        setIsImporting(false);
      }
    },
    [loadCsvImports],
  );

  const deleteCsvImport = useCallback(async (tableName: string): Promise<boolean> => {
    setDeletingCsvTableNames((prev) => [...prev, tableName]);
    try {
      await deleteCsvImportRequest(tableName);
      setCsvImports((prev) => prev.filter((item) => item.table_name !== tableName));
      setError(null);
      return true;
    } catch (deleteError) {
      setError(toErrorMessage(deleteError, "Failed to delete CSV import"));
      return false;
    } finally {
      setDeletingCsvTableNames((prev) => prev.filter((name) => name !== tableName));
    }
  }, []);

  return useMemo(
    () => ({
      csvImports,
      isLoading,
      isImporting,
      deletingCsvTableNames,
      error,
      loadCsvImports,
      importCsv,
      deleteCsvImport,
    }),
    [csvImports, isLoading, isImporting, deletingCsvTableNames, error, loadCsvImports, importCsv, deleteCsvImport],
  );
};
