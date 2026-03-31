export interface DatabaseSchemaColumn {
  name: string;
  data_type: string;
}

export interface DatabaseSchemaTable {
  schema: string;
  name: string;
  columns: DatabaseSchemaColumn[];
  description: string | null;
}

export interface DatabaseSchemaResponse {
  dialect: string;
  tables: DatabaseSchemaTable[];
}

export interface CsvImportResponse {
  schema: string;
  table_name: string;
  columns: string[];
  imported_rows: number;
  description: string | null;
}

export interface CsvImportItem {
  schema: string;
  table_name: string;
  source_file: string | null;
  imported_rows: number;
  columns: string[];
  imported_at: string | null;
  description: string | null;
}

export interface CsvImportListResponse {
  imports: CsvImportItem[];
}
