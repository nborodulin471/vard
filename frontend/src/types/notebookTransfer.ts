import type { CellExecutionStatus, CellLanguage, CellOutput, CellType, Notebook } from "./ide";

export const APP_NOTEBOOK_FORMAT = "collab_ide_notebook" as const;
export const APP_NOTEBOOK_VERSION = "1.0" as const;

export interface NotebookDocumentMeta {
  title: string;
  metadata: Record<string, unknown>;
}

export interface NotebookDocumentCell {
  order_index: number;
  type: CellType;
  language: CellLanguage;
  source: string;
  output: CellOutput | null;
  execution_status: CellExecutionStatus;
}

export interface AppNotebookDocument {
  format: typeof APP_NOTEBOOK_FORMAT;
  version: typeof APP_NOTEBOOK_VERSION;
  notebook: NotebookDocumentMeta;
  cells: NotebookDocumentCell[];
}

export interface NotebookImportResponse {
  format: "app_json";
  notebook: Notebook;
  imported_cells: number;
}
