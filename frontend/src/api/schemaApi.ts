import type { CsvImportListResponse, CsvImportResponse, DatabaseSchemaResponse } from "../types/schema";
import { apiDelete, apiGet, apiPostForm } from "./http";

export const getDatabaseSchema = async (): Promise<DatabaseSchemaResponse> => {
  return apiGet<DatabaseSchemaResponse>("/api/v1/schema");
};

export const importCsvToDatabaseRequest = async (file: File, tableName?: string): Promise<CsvImportResponse> => {
  const payload = new FormData();
  payload.append("file", file);
  if (tableName && tableName.trim().length > 0) {
    payload.append("table_name", tableName.trim());
  }
  return apiPostForm<CsvImportResponse>("/api/v1/schema/import-csv", payload);
};

export const listCsvImportsRequest = async (): Promise<CsvImportListResponse> => {
  return apiGet<CsvImportListResponse>("/api/v1/schema/csv-imports");
};

export const deleteCsvImportRequest = async (tableName: string): Promise<void> => {
  await apiDelete(`/api/v1/schema/csv-imports/${encodeURIComponent(tableName)}`);
};
