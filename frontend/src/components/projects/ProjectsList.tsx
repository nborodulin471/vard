import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import type { Project } from "../../types/ide";

interface ProjectsListProps {
  projects: Project[];
  deletingProjectIds: number[];
  onDeleteProject: (projectId: number, projectName: string) => Promise<void>;
}

export const ProjectsList = ({ projects, deletingProjectIds, onDeleteProject }: ProjectsListProps): JSX.Element => {
  const { t } = useTranslation();

  if (projects.length === 0) {
    return <p className="emptyState">{t("projectsList.empty")}</p>;
  }

  return (
    <ul className="projectList">
      {projects.map((project) => (
        <li key={project.id} className="projectCard">
          <div>
            <h3>{project.name}</h3>
            <p>{project.description ?? t("projectsList.noDescription")}</p>
          </div>
          <div className="projectCardActions">
            <Link to={`/projects/${project.id}/notebooks`}>{t("projectsList.openIde")}</Link>
            <button
              type="button"
              className="projectDeleteButton"
              onClick={() => void onDeleteProject(project.id, project.name)}
              disabled={deletingProjectIds.includes(project.id)}
            >
              {deletingProjectIds.includes(project.id) ? t("common.loading") : t("common.delete")}
            </button>
          </div>
        </li>
      ))}
    </ul>
  );
};
