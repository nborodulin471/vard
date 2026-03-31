import type { CellLanguage, CellType, ExecutableCellLanguage } from "./ide";

export interface AINotebookContextCell {
  cell_id: number;
  order_index: number;
  type: CellType;
  language: CellLanguage;
  source: string;
}

export interface AISchemaTableContext {
  name: string;
  columns: AISchemaColumnContext[];
}

export interface AISchemaColumnContext {
  name: string;
  data_type: string;
}

export interface AISchemaContext {
  dialect: string;
  tables: AISchemaTableContext[];
}

export interface AIChatMessage {
  role: "user" | "assistant";
  text: string;
}

export interface AISuggestRequest {
  cell_id: number;
  language: CellLanguage;
  source: string;
  user_prompt?: string | null;
  response_language?: "ru" | "en" | null;
  notebook_context: AINotebookContextCell[];
  schema_context?: AISchemaContext | null;
  chat_history?: AIChatMessage[];
}

export interface AISuggestResponse {
  response: string;
}

export interface AIAutocompleteRequest {
  cell_id: number;
  language: ExecutableCellLanguage;
  source: string;
  cursor_offset: number;
  notebook_context?: AINotebookContextCell[];
  schema_context?: AISchemaContext | null;
}

export interface AIAutocompleteSuggestion {
  label: string;
  insert_text: string;
  detail?: string | null;
}

export interface AIAutocompleteResponse {
  provider: string;
  model: string;
  suggestion: AIAutocompleteSuggestion | null;
}
