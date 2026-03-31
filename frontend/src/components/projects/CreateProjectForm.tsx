import { FormEvent, useState } from "react";
import { useTranslation } from "react-i18next";

interface CreateProjectFormProps {
  onCreate: (name: string, description: string) => Promise<void>;
  isSubmitting: boolean;
}

export const CreateProjectForm = ({ onCreate, isSubmitting }: CreateProjectFormProps): JSX.Element => {
  const { t } = useTranslation();
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");

  const handleSubmit = async (event: FormEvent<HTMLFormElement>): Promise<void> => {
    event.preventDefault();
    const normalizedName = name.trim();
    if (!normalizedName) {
      return;
    }

    await onCreate(normalizedName, description.trim());
    setName("");
    setDescription("");
  };

  return (
    <form className="projectForm" onSubmit={(event) => void handleSubmit(event)}>
      <input
        type="text"
        placeholder={t("projectForm.projectName")}
        value={name}
        onChange={(event) => setName(event.target.value)}
        disabled={isSubmitting}
      />
      <input
        type="text"
        placeholder={t("projectForm.descriptionOptional")}
        value={description}
        onChange={(event) => setDescription(event.target.value)}
        disabled={isSubmitting}
      />
      <button type="submit" disabled={isSubmitting || !name.trim()}>
        {isSubmitting ? t("projectForm.creating") : t("common.createProject")}
      </button>
    </form>
  );
};
