import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { deleteCsvImportRequest, importCsvToDatabaseRequest, listCsvImportsRequest } from "../api/schemaApi";
import { useCsvImports } from "./useCsvImports";
import type { CsvImportItem, CsvImportResponse } from "../types/schema";

vi.mock("../api/schemaApi", () => ({
  deleteCsvImportRequest: vi.fn(),
  importCsvToDatabaseRequest: vi.fn(),
  listCsvImportsRequest: vi.fn(),
}));

const mockedDeleteCsvImportRequest = vi.mocked(deleteCsvImportRequest);
const mockedImportCsvToDatabaseRequest = vi.mocked(importCsvToDatabaseRequest);
const mockedListCsvImportsRequest = vi.mocked(listCsvImportsRequest);

const buildCsvImportItem = (overrides?: Partial<CsvImportItem>): CsvImportItem => ({
  schema: "public",
  table_name: "sales_demo",
  source_file: "sales.csv",
  imported_rows: 2,
  columns: ["id", "amount"],
  imported_at: "2026-01-01T00:00:00Z",
  description: null,
  ...overrides,
});

const buildCsvImportResponse = (overrides?: Partial<CsvImportResponse>): CsvImportResponse => ({
  schema: "public",
  table_name: "sales_demo",
  columns: ["id", "amount"],
  imported_rows: 2,
  description: null,
  ...overrides,
});

describe("useCsvImports", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("loads CSV imports on mount", async () => {
    mockedListCsvImportsRequest.mockResolvedValueOnce({
      imports: [buildCsvImportItem()],
    });

    const { result } = renderHook(() => useCsvImports());

    await waitFor(() => {
      expect(result.current.csvImports.map((item) => item.table_name)).toEqual(["sales_demo"]);
    });
    expect(result.current.error).toBeNull();
  });

  it("reloads CSV list after successful import", async () => {
    mockedListCsvImportsRequest
      .mockResolvedValueOnce({ imports: [] })
      .mockResolvedValueOnce({ imports: [buildCsvImportItem({ table_name: "uploaded_table" })] });
    mockedImportCsvToDatabaseRequest.mockResolvedValueOnce(
      buildCsvImportResponse({ table_name: "uploaded_table" }),
    );

    const { result } = renderHook(() => useCsvImports());

    await waitFor(() => {
      expect(result.current.csvImports).toEqual([]);
    });

    await act(async () => {
      await result.current.importCsv(new File(["id\n1"], "demo.csv", { type: "text/csv" }));
    });

    expect(result.current.csvImports.map((item) => item.table_name)).toEqual(["uploaded_table"]);
    expect(result.current.error).toBeNull();
  });

  it("keeps current list when delete request fails", async () => {
    mockedListCsvImportsRequest.mockResolvedValueOnce({
      imports: [buildCsvImportItem()],
    });
    mockedDeleteCsvImportRequest.mockRejectedValueOnce(new Error("Delete CSV failed"));

    const { result } = renderHook(() => useCsvImports());

    await waitFor(() => {
      expect(result.current.csvImports.map((item) => item.table_name)).toEqual(["sales_demo"]);
    });

    await act(async () => {
      await result.current.deleteCsvImport("sales_demo");
    });

    expect(result.current.csvImports.map((item) => item.table_name)).toEqual(["sales_demo"]);
    expect(result.current.error).toBe("Delete CSV failed");
  });
});
