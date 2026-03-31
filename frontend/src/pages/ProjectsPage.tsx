import { useState } from "react";
import { useTranslation } from "react-i18next";
import { AppHeader } from "../components/layout/AppHeader";
import { CreateProjectForm } from "../components/projects/CreateProjectForm";
import { ProjectsList } from "../components/projects/ProjectsList";
import { useProjects } from "../hooks/useProjects";

export const ProjectsPage = (): JSX.Element => {
  const { t } = useTranslation();
  const { projects, deletingProjectIds, isLoading, error, createProject, deleteProject } = useProjects();
  const [isCreating, setIsCreating] = useState(false);

  const handleCreateProject = async (name: string, description: string): Promise<void> => {
    setIsCreating(true);
    try {
      await createProject(name, description);
    } finally {
      setIsCreating(false);
    }
  };

  const handleDeleteProject = async (projectId: number, projectName: string): Promise<void> => {
    const isConfirmed = window.confirm(`Delete project "${projectName}"?`);
    if (!isConfirmed) {
      return;
    }

    await deleteProject(projectId);
  };

  return (
    <div className="pageContainer">
      <AppHeader title={t("common.projects")} subtitle={t("projectsPage.subtitle")} />

      <section className="surface">
        <CreateProjectForm onCreate={handleCreateProject} isSubmitting={isCreating} />
        {isLoading ? (
          <p className="secondaryLine">{t("projectsPage.loadingProjects")}</p>
        ) : (
          <ProjectsList projects={projects} deletingProjectIds={deletingProjectIds} onDeleteProject={handleDeleteProject} />
        )}
        {error ? <p className="errorLine">{error}</p> : null}
      </section>
    </div>
  );
};

