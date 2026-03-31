import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { useProjects } from "./useProjects";
import {
  createProjectRequest,
  deleteProjectRequest,
  listProjects,
} from "../api/projectsApi";
import type { Project } from "../types/ide";

vi.mock("../api/projectsApi", () => ({
  createProjectRequest: vi.fn(),
  deleteProjectRequest: vi.fn(),
  listProjects: vi.fn(),
}));

const mockedCreateProjectRequest = vi.mocked(createProjectRequest);
const mockedDeleteProjectRequest = vi.mocked(deleteProjectRequest);
const mockedListProjects = vi.mocked(listProjects);

const buildProject = (overrides?: Partial<Project>): Project => ({
  id: 1,
  owner_id: 1,
  name: "Project",
  description: null,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
  ...overrides,
});

describe("useProjects", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("loads projects list", async () => {
    mockedListProjects.mockResolvedValueOnce([
      buildProject({ id: 1, name: "A" }),
      buildProject({ id: 2, name: "B" }),
    ]);

    const { result } = renderHook(() => useProjects());

    await waitFor(() => {
      expect(result.current.projects.map((project) => project.id)).toEqual([1, 2]);
    });
  });

  it("removes optimistic project when create request fails", async () => {
    mockedListProjects.mockResolvedValueOnce([]);
    mockedCreateProjectRequest.mockRejectedValueOnce(new Error("Create project failed"));

    const { result } = renderHook(() => useProjects());

    await waitFor(() => {
      expect(result.current.projects).toEqual([]);
    });

    await act(async () => {
      await result.current.createProject("Demo", "");
    });

    expect(result.current.projects).toEqual([]);
    expect(result.current.error).toBe("Create project failed");
  });

  it("restores only deleted project when delete request fails", async () => {
    mockedListProjects.mockResolvedValueOnce([
      buildProject({ id: 1, name: "First" }),
      buildProject({ id: 2, name: "Second" }),
    ]);
    mockedDeleteProjectRequest.mockRejectedValueOnce(new Error("Delete project failed"));

    const { result } = renderHook(() => useProjects());

    await waitFor(() => {
      expect(result.current.projects.map((project) => project.id)).toEqual([1, 2]);
    });

    await act(async () => {
      await result.current.deleteProject(2);
    });

    expect(result.current.projects.map((project) => project.id)).toEqual([1, 2]);
    expect(result.current.error).toBe("Delete project failed");
  });
});
