import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Editor, { type OnMount } from "@monaco-editor/react";
import type { editor as MonacoEditor } from "monaco-editor";
import { CellToolbar } from "./CellToolbar";
import { OutputView } from "./OutputView";
import { useCodeCellAIAutocomplete } from "../../hooks/useCodeCellAIAutocomplete";
import type { AISchemaContext } from "../../types/ai";
import type { NotebookCollaboration } from "../../types/collaboration";
import type { Cell, CellMoveDirection, ExecutableCellLanguage, RunCellPayload, UpdateCellPayload } from "../../types/ide";

interface CodeCellProps {
  cell: Cell;
  isSelected: boolean;
  onSelect: () => void;
  canMoveUp: boolean;
  canMoveDown: boolean;
  onMove: (cellId: number, direction: CellMoveDirection) => Promise<void>;
  onUpdate: (cellId: number, payload: UpdateCellPayload) => Promise<void>;
  onSourceChange: (cellId: number, source: string) => void;
  onSaveSource: (cellId: number, source: string) => Promise<void>;
  onRun: (cellId: number, payload: RunCellPayload) => Promise<void>;
  onDelete: (cellId: number) => Promise<void>;
  schemaContext?: AISchemaContext | null;
  collaboration: NotebookCollaboration;
  canEdit: boolean;
}

const toCodeLanguage = (language: Cell["language"]): ExecutableCellLanguage => {
  if (language === "python" || language === "sql" || language === "r") {
    return language;
  }
  return "python";
};

export const CodeCell = ({
  cell,
  isSelected,
  onSelect,
  canMoveUp,
  canMoveDown,
  onMove,
  onUpdate,
  onSourceChange,
  onSaveSource,
  onRun,
  onDelete,
  schemaContext = null,
  collaboration,
  canEdit,
}: CodeCellProps): JSX.Element => {
  const [draftSource, setDraftSource] = useState(cell.source);
  const [isBusy, setIsBusy] = useState(false);
  const language = useMemo(() => toCodeLanguage(cell.language), [cell.language]);
  const bindingCleanupRef = useRef<(() => void) | null>(null);
  const editorRef = useRef<MonacoEditor.IStandaloneCodeEditor | null>(null);
  const { isLoadingSuggestion, requestSuggestionAtCursor } = useCodeCellAIAutocomplete({
    cellId: cell.id,
    language,
    schemaContext,
  });

  useEffect(() => {
    const unsubscribe = collaboration.observeCellSource(cell.id, cell.source, (nextSource) => {
      setDraftSource(nextSource);
    });

    return () => {
      unsubscribe();
    };
  }, [cell.id, cell.source, collaboration]);

  useEffect(() => {
    return () => {
      bindingCleanupRef.current?.();
      bindingCleanupRef.current = null;
      editorRef.current = null;
    };
  }, []);

  const rebindEditorIntegrations = useCallback((): void => {
    const editorInstance = editorRef.current;
    if (editorInstance === null) {
      return;
    }

    bindingCleanupRef.current?.();
    bindingCleanupRef.current = collaboration.bindMonaco(cell.id, editorInstance, cell.source);
  }, [cell.id, cell.source, collaboration.bindMonaco]);

  useEffect(() => {
    // Rebind after realtime provider reconnects; this prevents stale/no-op bindings created before Yjs socket became ready.
    rebindEditorIntegrations();
  }, [collaboration.isConnected, rebindEditorIntegrations]);

  const getCurrentSource = (): string => {
    return collaboration.getCellSource(cell.id, draftSource);
  };

  const handleSave = async (): Promise<void> => {
    if (!canEdit) {
      return;
    }

    const currentSource = getCurrentSource();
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

  const handleRun = async (): Promise<void> => {
    if (!canEdit) {
      return;
    }

    const currentSource = getCurrentSource();
    setIsBusy(true);
    try {
      await onRun(cell.id, { language, source: currentSource });
    } finally {
      setIsBusy(false);
    }
  };

  const handleLanguageChange = async (nextLanguage: ExecutableCellLanguage): Promise<void> => {
    if (!canEdit) {
      return;
    }

    setIsBusy(true);
    try {
      await onUpdate(cell.id, { language: nextLanguage });
    } finally {
      setIsBusy(false);
    }
  };

  const handleDelete = async (): Promise<void> => {
    if (!canEdit) {
      return;
    }

    setIsBusy(true);
    try {
      await onDelete(cell.id);
    } finally {
      setIsBusy(false);
    }
  };

  const handleAiComplete = async (): Promise<void> => {
    if (!canEdit) {
      return;
    }

    const editorInstance = editorRef.current;
    if (editorInstance === null) {
      return;
    }

    const position = editorInstance.getPosition();
    if (position === null) {
      return;
    }

    const completion = await requestSuggestionAtCursor(editorInstance);
    if (completion === null || completion.insertText.trim().length === 0) {
      return;
    }

    editorInstance.pushUndoStop();
    editorInstance.executeEdits("ai-autocomplete-button", [
      {
        range: {
          startLineNumber: position.lineNumber,
          endLineNumber: position.lineNumber,
          startColumn: position.column,
          endColumn: position.column,
        },
        text: completion.insertText,
        forceMoveMarkers: true,
      },
    ]);
    editorInstance.pushUndoStop();
    editorInstance.focus();
  };

  const handleEditorMount: OnMount = (editorInstance, monacoInstance) => {
    editorRef.current = editorInstance;

    // Keep manual save available after removing toolbar save action.
    editorInstance.addCommand(monacoInstance.KeyMod.CtrlCmd | monacoInstance.KeyCode.KeyS, () => {
      void handleSave();
    });

    rebindEditorIntegrations();
  };

  return (
    <article
      className={`cellCard codeCellCard${isSelected ? " cellCardSelected" : ""}`}
      onMouseDownCapture={onSelect}
      data-cell-id={cell.id}
    >
      <CellToolbar
        cellType="code"
        language={language}
        canMoveUp={canMoveUp}
        canMoveDown={canMoveDown}
        onMoveUp={() => onMove(cell.id, "up")}
        onMoveDown={() => onMove(cell.id, "down")}
        onRun={handleRun}
        onDelete={handleDelete}
        onAiComplete={handleAiComplete}
        onLanguageChange={handleLanguageChange}
        isBusy={isBusy || cell.execution_status === "running"}
        isAiSuggesting={isLoadingSuggestion}
        isReadOnly={!canEdit}
      />

      <Editor
        key={`${cell.id}-${language}`}
        height="180px"
        language={language}
        defaultValue={draftSource}
        onMount={handleEditorMount}
        onChange={(nextValue) => {
          if (!canEdit) {
            return;
          }
          const nextSource = nextValue ?? "";
          setDraftSource(nextSource);
          // MonacoBinding already syncs editor text into Yjs. Avoid full Y.Text rewrite on each keypress in connected mode.
          if (!collaboration.isConnected) {
            collaboration.setCellSource(cell.id, nextSource, cell.source);
          }
          onSourceChange(cell.id, nextSource);
        }}
        options={{
          minimap: { enabled: false },
          automaticLayout: true,
          fontSize: 13,
          lineNumbers: "on",
          scrollBeyondLastLine: false,
          wordWrap: "on",
          padding: { top: 10, bottom: 8 },
          inlineSuggest: { enabled: false },
          tabCompletion: "off",
          quickSuggestions: true,
          suggestOnTriggerCharacters: true,
          readOnly: !canEdit,
        }}
      />

      <OutputView output={cell.output} status={cell.execution_status} />
    </article>
  );
};
