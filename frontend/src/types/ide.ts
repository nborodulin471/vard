export type CellType = "code" | "markdown";
export type CellLanguage = "python" | "sql" | "r" | "markdown";
export type CellExecutionStatus = "idle" | "running" | "succeeded" | "failed";
export type CellOutputType = "text" | "table";
export type ExecutableCellLanguage = Extract<CellLanguage, "python" | "sql" | "r">;
export type CellMoveDirection = "up" | "down";

export interface Project {
  id: number;
  owner_id: number;
  name: string;
  description: string | null;
  created_at: string;
  updated_at: string;
}

export interface Notebook {
  id: number;
  project_id: number;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface Cell {
  id: number;
  notebook_id: number;
  order_index: number;
  type: CellType;
  language: CellLanguage;
  source: string;
  output: CellOutput | null;
  execution_status: CellExecutionStatus;
  created_at: string;
  updated_at: string;
}

export interface CreateProjectPayload {
  name: string;
  description?: string | null;
}

export interface CreateNotebookPayload {
  title: string;
}

export interface CreateCellPayload {
  order_index: number;
  type: CellType;
  language: CellLanguage;
  source: string;
  output?: CellOutput | null;
  execution_status?: CellExecutionStatus;
}

export interface UpdateCellPayload {
  order_index?: number;
  type?: CellType;
  language?: CellLanguage;
  source?: string;
  output?: CellOutput | null;
  execution_status?: CellExecutionStatus;
}

export interface RunCellPayload {
  language: ExecutableCellLanguage;
  source: string;
}

export type SqlCellValue = string | number | boolean | null;

export interface TextExecutionOutput {
  stdout: string;
  stderr: string;
  result: string | null;
}

export interface TableExecutionOutput {
  columns: string[];
  rows: SqlCellValue[][];
  row_count: number;
}

export interface CellOutput {
  output_type: CellOutputType;
  text: TextExecutionOutput | null;
  table: TableExecutionOutput | null;
  error: string | null;
}

export interface ExecuteCellPayload {
  source?: string;
}

export interface ExecuteCellResponse {
  status: CellExecutionStatus;
  language: ExecutableCellLanguage;
  output_type: CellOutputType;
  output: TextExecutionOutput | TableExecutionOutput | null;
  error: string | null;
}
