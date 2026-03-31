import type { CreateNotebookPayload, Notebook } from "../types/ide";
import type { AppNotebookDocument, NotebookImportResponse } from "../types/notebookTransfer";
import { apiGet, apiPost } from "./http";

export const listProjectNotebooks = async (projectId: number): Promise<Notebook[]> => {
  return apiGet<Notebook[]>(`/api/v1/projects/${projectId}/notebooks`);
};

export const createNotebookRequest = async (
  projectId: number,
  payload: CreateNotebookPayload,
): Promise<Notebook> => {
  return apiPost<Notebook, CreateNotebookPayload>(`/api/v1/projects/${projectId}/notebooks`, payload);
};

export const exportNotebookRequest = async (notebookId: number): Promise<AppNotebookDocument> => {
  return apiGet<AppNotebookDocument>(`/api/v1/notebooks/${notebookId}/export?format=app_json`);
};

export const importNotebookRequest = async (
  projectId: number,
  payload: AppNotebookDocument,
): Promise<NotebookImportResponse> => {
  return apiPost<NotebookImportResponse, AppNotebookDocument>(
    `/api/v1/projects/${projectId}/notebooks/import?format=app_json`,
    payload,
  );
};
