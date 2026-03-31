import type { Cell, CreateCellPayload, ExecuteCellPayload, ExecuteCellResponse, RunCellPayload, UpdateCellPayload } from "../types/ide";
import { apiDelete, apiGet, apiPatch, apiPost } from "./http";

export const listNotebookCells = async (notebookId: number): Promise<Cell[]> => {
  return apiGet<Cell[]>(`/api/v1/notebooks/${notebookId}/cells`);
};

export const createCellRequest = async (notebookId: number, payload: CreateCellPayload): Promise<Cell> => {
  return apiPost<Cell, CreateCellPayload>(`/api/v1/notebooks/${notebookId}/cells`, payload);
};

export const updateCellRequest = async (cellId: number, payload: UpdateCellPayload): Promise<Cell> => {
  return apiPatch<Cell, UpdateCellPayload>(`/api/v1/cells/${cellId}`, payload);
};

export const getCellRequest = async (cellId: number): Promise<Cell> => {
  return apiGet<Cell>(`/api/v1/cells/${cellId}`);
};

export const executeCellRequest = async (cellId: number, payload: ExecuteCellPayload): Promise<ExecuteCellResponse> => {
  return apiPost<ExecuteCellResponse, ExecuteCellPayload>(`/api/v1/cells/${cellId}/execute`, payload);
};

export const runCellRequest = async (cellId: number, payload: RunCellPayload): Promise<Cell> => {
  await executeCellRequest(cellId, { source: payload.source });
  return getCellRequest(cellId);
};

export const deleteCellRequest = async (cellId: number): Promise<void> => {
  await apiDelete(`/api/v1/cells/${cellId}`);
};
