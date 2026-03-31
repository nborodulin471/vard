import type { CreateProjectPayload, Project } from "../types/ide";
import { apiDelete, apiGet, apiPost } from "./http";

export const listProjects = async (): Promise<Project[]> => {
  return apiGet<Project[]>("/api/v1/projects");
};

export const createProjectRequest = async (payload: CreateProjectPayload): Promise<Project> => {
  return apiPost<Project, CreateProjectPayload>("/api/v1/projects", payload);
};

export const deleteProjectRequest = async (projectId: number): Promise<void> => {
  await apiDelete(`/api/v1/projects/${projectId}`);
};
