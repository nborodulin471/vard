import { useState } from "react";
import { useTranslation } from "react-i18next";
import { CellList } from "./CellList";
import type { AISchemaContext } from "../../types/ai";
import type { Cell, CellMoveDirection, CellType, Notebook, RunCellPayload, UpdateCellPayload } from "../../types/ide";
import type { NotebookCollaboration } from "../../types/collaboration";

interface NotebookEditorProps {
  notebook: Notebook | null;
  cells: Cell[];
  selectedCellId: number | null;
  onSelectCell: (cellId: number) => void;
  onAddCell: (type: CellType) => Promise<void>;
  onMoveCell: (cellId: number, direction: CellMoveDirection) => Promise<void>;
  onUpdateCell: (cellId: number, payload: UpdateCellPayload) => Promise<void>;
  onSourceChange: (cellId: number, source: string) => void;
  onSaveSource: (cellId: number, source: string) => Promise<void>;
  onRunCell: (cellId: number, payload: RunCellPayload) => Promise<void>;
  onDeleteCell: (cellId: number) => Promise<void>;
  schemaContext?: AISchemaContext | null;
  collaboration: NotebookCollaboration;
  canEdit: boolean;
}

export const NotebookEditor = ({
  notebook,
  cells,
  selectedCellId,
  onSelectCell,
  onAddCell,
  onMoveCell,
  onUpdateCell,
  onSourceChange,
  onSaveSource,
  onRunCell,
  onDeleteCell,
  schemaContext = null,
  collaboration,
  canEdit,
}: NotebookEditorProps): JSX.Element => {
  const { t } = useTranslation();
  const [newCellType, setNewCellType] = useState<CellType>("code");
  const [isAddingCell, setIsAddingCell] = useState(false);

  if (!notebook) {
    return (
      <section className="panelSection fullHeight">
        <h2>{t("notebookEditor.title")}</h2>
        <p className="emptyState">{t("notebookEditor.empty")}</p>
      </section>
    );
  }

  const handleAddCell = async (): Promise<void> => {
    setIsAddingCell(true);
    try {
      await onAddCell(newCellType);
    } finally {
      setIsAddingCell(false);
    }
  };

  return (
    <section className="panelSection fullHeight notebookEditorRoot">
      <div className="sectionRow">
        <h2>{notebook.title}</h2>
        <div className="addCellControls">
          {!canEdit ? <span className="readonlyTag">{t("notebookEditor.viewerMode")}</span> : null}
          <select value={newCellType} onChange={(event) => setNewCellType(event.target.value as CellType)} disabled={!canEdit}>
            <option value="code">{t("notebookEditor.code")}</option>
            <option value="markdown">{t("notebookEditor.markdown")}</option>
          </select>
          <button type="button" onClick={() => void handleAddCell()} disabled={isAddingCell || !canEdit}>
            {isAddingCell ? t("notebookEditor.adding") : t("notebookEditor.addCell")}
          </button>
        </div>
      </div>

      <CellList
        cells={cells}
        selectedCellId={selectedCellId}
        onSelectCell={onSelectCell}
        onMoveCell={onMoveCell}
        onUpdateCell={onUpdateCell}
        onSourceChange={onSourceChange}
        onSaveSource={onSaveSource}
        onRunCell={onRunCell}
        onDeleteCell={onDeleteCell}
        schemaContext={schemaContext}
        collaboration={collaboration}
        canEdit={canEdit}
      />
    </section>
  );
};
