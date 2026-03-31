import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { CellToolbar } from "./CellToolbar";
import { OutputView } from "./OutputView";
import type { NotebookCollaboration } from "../../types/collaboration";
import type { Cell, CellMoveDirection } from "../../types/ide";

interface MarkdownCellProps {
  cell: Cell;
  isSelected: boolean;
  onSelect: () => void;
  canMoveUp: boolean;
  canMoveDown: boolean;
  onMove: (cellId: number, direction: CellMoveDirection) => Promise<void>;
  onSourceChange: (cellId: number, source: string) => void;
  onSaveSource: (cellId: number, source: string) => Promise<void>;
  collaboration: NotebookCollaboration;
  canEdit: boolean;
}

const escapeHtml = (value: string): string => {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
};

const markdownToHtml = (value: string): string => {
  // Escape HTML first to avoid rendering raw tags from user input.
  const escaped = escapeHtml(value);
  return escaped
    .replace(/^### (.*)$/gm, "<h3>$1</h3>")
    .replace(/^## (.*)$/gm, "<h2>$1</h2>")
    .replace(/^# (.*)$/gm, "<h1>$1</h1>")
    .replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")
    .replace(/\*(.*?)\*/g, "<em>$1</em>")
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\n/g, "<br />");
};

export const MarkdownCell = ({
  cell,
  isSelected,
  onSelect,
  canMoveUp,
  canMoveDown,
  onMove,
  onSourceChange,
  onSaveSource,
  collaboration,
  canEdit,
}: MarkdownCellProps): JSX.Element => {
  const { t } = useTranslation();
  const [draftSource, setDraftSource] = useState(cell.source);
  const [isPreviewMode, setIsPreviewMode] = useState(false);
  const [isBusy, setIsBusy] = useState(false);

  useEffect(() => {
    const unsubscribe = collaboration.observeCellSource(cell.id, cell.source, (nextSource) => {
      setDraftSource(nextSource);
    });

    return () => {
      unsubscribe();
    };
  }, [cell.id, cell.source, collaboration]);

  const previewHtml = useMemo(() => markdownToHtml(draftSource), [draftSource]);
  const remoteCursors = collaboration.getMarkdownCursors(cell.id);

  const handleSave = async (): Promise<void> => {
    if (!canEdit) {
      return;
    }

    const currentSource = collaboration.getCellSource(cell.id, draftSource);
    if (currentSource === cell.source) {
      return;
    }

    setIsBusy(true);
    try {
      await onSaveSource(cell.id, currentSource);
    } finally {
      setIsBusy(false);
    }
  };

  return (
    <article
      className={`cellCard${isSelected ? " cellCardSelected" : ""}`}
      onMouseDownCapture={onSelect}
      data-cell-id={cell.id}
    >
      <CellToolbar
        cellType="markdown"
        canMoveUp={canMoveUp}
        canMoveDown={canMoveDown}
        onMoveUp={() => onMove(cell.id, "up")}
        onMoveDown={() => onMove(cell.id, "down")}
        onTogglePreview={() => setIsPreviewMode((prev) => !prev)}
        isPreviewMode={isPreviewMode}
        isBusy={isBusy}
        isReadOnly={!canEdit}
      />

      {isPreviewMode ? (
        <div className="markdownPreview" dangerouslySetInnerHTML={{ __html: previewHtml }} />
      ) : (
        <textarea
          className="markdownInput"
          value={draftSource}
          onChange={(event) => {
            if (!canEdit) {
              return;
            }
            const nextSource = event.target.value;
            setDraftSource(nextSource);
            collaboration.setCellSource(cell.id, nextSource, cell.source);
            onSourceChange(cell.id, nextSource);
          }}
          onSelect={(event) => {
            if (!canEdit) {
              return;
            }
            const target = event.currentTarget;
            collaboration.updateMarkdownCursor(cell.id, target.selectionStart, target.selectionEnd);
          }}
          onBlur={() => {
            if (canEdit) {
              collaboration.clearMarkdownCursor();
            }
          }}
          onKeyDown={(event) => {
            if (!canEdit) {
              return;
            }
            if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s") {
              event.preventDefault();
              void handleSave();
            }
          }}
          placeholder={t("markdownCell.placeholder")}
          readOnly={!canEdit}
        />
      )}

      {remoteCursors.length > 0 ? (
        <p className="secondaryLine">
          {t("markdownCell.editingNow")}:{" "}
          {remoteCursors.map((cursor) => `${cursor.name} (${cursor.anchor}-${cursor.head})`).join(", ")}
        </p>
      ) : null}

      <OutputView output={cell.output} status={cell.execution_status} />
    </article>
  );
};

