import { useTranslation } from "react-i18next";
import { CodeCell } from "./CodeCell";
import { MarkdownCell } from "./MarkdownCell";
import type { AISchemaContext } from "../../types/ai";
import type { Cell, CellMoveDirection, RunCellPayload, UpdateCellPayload } from "../../types/ide";
import type { NotebookCollaboration } from "../../types/collaboration";

interface CellListProps {
  cells: Cell[];
  selectedCellId: number | null;
  onSelectCell: (cellId: number) => void;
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

export const CellList = ({
  cells,
  selectedCellId,
  onSelectCell,
  onMoveCell,
  onUpdateCell,
  onSourceChange,
  onSaveSource,
  onRunCell,
  onDeleteCell,
  schemaContext = null,
  collaboration,
  canEdit,
}: CellListProps): JSX.Element => {
  const { t } = useTranslation();

  if (cells.length === 0) {
    return <p className="emptyState">{t("cellList.empty")}</p>;
  }

  return (
    <div className="cellList">
      {cells.map((cell, index) => {
        const canMoveUp = index > 0;
        const canMoveDown = index < cells.length - 1;

        if (cell.type === "markdown") {
          return (
            <MarkdownCell
              key={cell.id}
              cell={cell}
              isSelected={selectedCellId === cell.id}
              onSelect={() => onSelectCell(cell.id)}
              canMoveUp={canMoveUp}
              canMoveDown={canMoveDown}
              onMove={onMoveCell}
              onSourceChange={onSourceChange}
              onSaveSource={onSaveSource}
              collaboration={collaboration}
              canEdit={canEdit}
            />
          );
        }

        return (
          <CodeCell
            key={cell.id}
            cell={cell}
            isSelected={selectedCellId === cell.id}
            onSelect={() => onSelectCell(cell.id)}
            canMoveUp={canMoveUp}
            canMoveDown={canMoveDown}
            onMove={onMoveCell}
            onUpdate={onUpdateCell}
            onSourceChange={onSourceChange}
            onSaveSource={onSaveSource}
            onRun={onRunCell}
            onDelete={onDeleteCell}
            schemaContext={schemaContext}
            collaboration={collaboration}
            canEdit={canEdit}
          />
        );
      })}
    </div>
  );
};
