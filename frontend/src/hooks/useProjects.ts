import { useEffect, useState } from "react";
import { createProjectRequest, deleteProjectRequest, listProjects } from "../api/projectsApi";
import type { Project } from "../types/ide";

const buildTemporaryProject = (name: string, description: string): Project => {
  const now = new Date().toISOString();
  return {
    id: -Date.now(),
    owner_id: -1,
    name,
    description: description || null,
    created_at: now,
    updated_at: now,
  };
};

export const useProjects = () => {
  const [projects, setProjects] = useState<Project[]>([]);
  const [deletingProjectIds, setDeletingProjectIds] = useState<number[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadProjects = async (): Promise<void> => {
    setIsLoading(true);
    try {
      const data = await listProjects();
      setProjects(data);
      setError(null);
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Failed to load projects");
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    void loadProjects();
  }, []);

  const createProject = async (name: string, description: string): Promise<Project | null> => {
    const tempProject = buildTemporaryProject(name, description);
    setProjects((prev) => [tempProject, ...prev]);

    try {
      const createdProject = await createProjectRequest({
        name,
        description: description || null,
      });
      setProjects((prev) => prev.map((project) => (project.id === tempProject.id ? createdProject : project)));
      setError(null);
      return createdProject;
    } catch (createError) {
      // Rollback optimistic row on create failure.
      setProjects((prev) => prev.filter((project) => project.id !== tempProject.id));
      setError(createError instanceof Error ? createError.message : "Failed to create project");
      return null;
    }
  };

  const deleteProject = async (projectId: number): Promise<boolean> => {
    const deletedProject = projects.find((project) => project.id === projectId) ?? null;
    const deletedProjectIndex = projects.findIndex((project) => project.id === projectId);
    setDeletingProjectIds((prev) => [...prev, projectId]);
    setProjects((prev) => prev.filter((project) => project.id !== projectId));

    try {
      await deleteProjectRequest(projectId);
      setError(null);
      return true;
    } catch (deleteError) {
      if (deletedProject !== null) {
        setProjects((current) => {
          if (current.some((project) => project.id === deletedProject.id)) {
            return current;
          }

          const next = [...current];
          const insertIndex = deletedProjectIndex >= 0 ? Math.min(deletedProjectIndex, next.length) : next.length;
          next.splice(insertIndex, 0, deletedProject);
          return next;
        });
      }
      setError(deleteError instanceof Error ? deleteError.message : "Failed to delete project");
      return false;
    } finally {
      setDeletingProjectIds((prev) => prev.filter((id) => id !== projectId));
    }
  };

  return {
    projects,
    deletingProjectIds,
    isLoading,
    error,
    loadProjects,
    createProject,
    deleteProject,
  };
};
