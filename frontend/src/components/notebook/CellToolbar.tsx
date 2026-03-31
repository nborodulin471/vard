import { useTranslation } from "react-i18next";
import type { CellType, ExecutableCellLanguage } from "../../types/ide";

interface CellToolbarProps {
  cellType: CellType;
  language?: ExecutableCellLanguage;
  canMoveUp: boolean;
  canMoveDown: boolean;
  onMoveUp: () => Promise<void>;
  onMoveDown: () => Promise<void>;
  onRun?: () => Promise<void>;
  onDelete?: () => Promise<void>;
  onAiComplete?: () => Promise<void>;
  onLanguageChange?: (language: ExecutableCellLanguage) => Promise<void>;
  onTogglePreview?: () => void;
  isPreviewMode?: boolean;
  isBusy?: boolean;
  isAiSuggesting?: boolean;
  isReadOnly?: boolean;
}

export const CellToolbar = ({
  cellType,
  language,
  canMoveUp,
  canMoveDown,
  onMoveUp,
  onMoveDown,
  onRun,
  onDelete,
  onAiComplete,
  onLanguageChange,
  onTogglePreview,
  isPreviewMode = false,
  isBusy = false,
  isAiSuggesting = false,
  isReadOnly = false,
}: CellToolbarProps): JSX.Element => {
  const { t } = useTranslation();
  const isCodeCell = cellType === "code";
  const controlsDisabled = isBusy || isReadOnly;
  const moveUpDisabled = controlsDisabled || !canMoveUp;
  const moveDownDisabled = controlsDisabled || !canMoveDown;
  const aiCompleteDisabled = controlsDisabled || isAiSuggesting;

  return (
    <div className={`cellToolbar${isCodeCell ? " codeCellToolbar" : ""}`}>
      <div className="cellToolbarLeft">
        <button type="button" onClick={() => void onMoveUp()} disabled={moveUpDisabled}>
          {t("cellToolbar.moveUp")}
        </button>
        <button type="button" onClick={() => void onMoveDown()} disabled={moveDownDisabled}>
          {t("cellToolbar.moveDown")}
        </button>

        {isCodeCell && language && onLanguageChange ? (
          <select
            value={language}
            onChange={(event) => void onLanguageChange(event.target.value as ExecutableCellLanguage)}
            disabled={controlsDisabled}
          >
            <option value="python">python</option>
            <option value="sql">sql</option>
            <option value="r">r</option>
          </select>
        ) : null}

        {!isCodeCell && onTogglePreview ? (
          <button type="button" onClick={onTogglePreview} disabled={isBusy}>
            {isPreviewMode ? t("common.edit") : t("common.preview")}
          </button>
        ) : null}
      </div>

      <div className="cellToolbarRight">
        {isCodeCell ? <span className="aiStatusTag">{isAiSuggesting ? t("cellToolbar.aiLoading") : t("cellToolbar.aiIdle")}</span> : null}
        {isCodeCell && onAiComplete ? (
          <button type="button" className="cellToolbarAction" onClick={() => void onAiComplete()} disabled={aiCompleteDisabled}>
            {t("cellToolbar.aiComplete")}
          </button>
        ) : null}
        {isCodeCell && onRun ? (
          <button type="button" className="cellToolbarAction" onClick={() => void onRun()} disabled={controlsDisabled}>
            {t("common.run")}
          </button>
        ) : null}
        {isCodeCell && onDelete ? (
          <button type="button" className="cellToolbarAction" onClick={() => void onDelete()} disabled={controlsDisabled}>
            {t("common.delete")}
          </button>
        ) : null}
      </div>
    </div>
  );
};
