import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { CodeCell } from "./CodeCell";
import type { NotebookCollaboration } from "../../types/collaboration";
import type { Cell } from "../../types/ide";

const editorState = vi.hoisted(() => {
  return {
    requestSuggestionAtCursor: vi.fn(),
    fakeEditor: {
      getPosition: vi.fn(() => ({ lineNumber: 1, column: 8 })),
      pushUndoStop: vi.fn(),
      executeEdits: vi.fn(),
      focus: vi.fn(),
      addCommand: vi.fn(),
    },
    fakeMonaco: {
      KeyMod: { CtrlCmd: 2048 },
      KeyCode: { KeyS: 49 },
    },
  };
});

vi.mock("react-i18next", () => ({
  useTranslation: () => ({
    t: (key: string) => {
      const map: Record<string, string> = {
        "cellToolbar.moveUp": "Move up",
        "cellToolbar.moveDown": "Move down",
        "cellToolbar.aiLoading": "AI loading",
        "cellToolbar.aiIdle": "AI idle",
        "cellToolbar.aiComplete": "AI Complete",
        "common.run": "Run",
        "common.delete": "Delete",
      };
      return map[key] ?? key;
    },
  }),
}));

vi.mock("@monaco-editor/react", async () => {
  const React = await import("react");

  return {
    __esModule: true,
    default: ({ onMount }: { onMount?: (editor: unknown, monaco: unknown) => void }) => {
      React.useEffect(() => {
        onMount?.(editorState.fakeEditor as never, editorState.fakeMonaco as never);
      }, [onMount]);

      return React.createElement("div", { "data-testid": "mock-editor" });
    },
  };
});

vi.mock("../../hooks/useCodeCellAIAutocomplete", () => ({
  useCodeCellAIAutocomplete: () => ({
    isLoadingSuggestion: false,
    requestSuggestionAtCursor: editorState.requestSuggestionAtCursor,
  }),
}));

vi.mock("./OutputView", () => ({
  OutputView: () => <div data-testid="output-view" />,
}));

const createCollaboration = (): NotebookCollaboration => ({
  enabled: true,
  isConnected: true,
  collaborators: [],
  error: null,
  bindMonaco: vi.fn(() => vi.fn()),
  getCellSource: vi.fn((_cellId: number, fallbackSource: string) => fallbackSource),
  setCellSource: vi.fn(),
  observeCellSource: vi.fn((_cellId: number, _fallbackSource: string, _onChange: (nextSource: string) => void) => vi.fn()),
  updateMarkdownCursor: vi.fn(),
  clearMarkdownCursor: vi.fn(),
  getMarkdownCursors: vi.fn(() => []),
});

const createCell = (): Cell => ({
  id: 10,
  notebook_id: 2,
  order_index: 0,
  type: "code",
  language: "python",
  source: 'print("',
  output: null,
  execution_status: "idle",
  created_at: "2026-03-31T10:00:00Z",
  updated_at: "2026-03-31T10:00:00Z",
});

describe("CodeCell", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("requests AI completion from toolbar button and inserts returned text into editor", async () => {
    const user = userEvent.setup();
    editorState.requestSuggestionAtCursor.mockResolvedValue({
      insertText: 'Hello, World!")',
      detail: "ollama/qwen2.5-coder:1.5b",
    });

    render(
      <CodeCell
        cell={createCell()}
        isSelected={false}
        onSelect={vi.fn()}
        canMoveUp={false}
        canMoveDown={false}
        onMove={vi.fn().mockResolvedValue(undefined)}
        onUpdate={vi.fn().mockResolvedValue(undefined)}
        onSourceChange={vi.fn()}
        onSaveSource={vi.fn().mockResolvedValue(undefined)}
        onRun={vi.fn().mockResolvedValue(undefined)}
        onDelete={vi.fn().mockResolvedValue(undefined)}
        collaboration={createCollaboration()}
        canEdit={true}
      />,
    );

    await user.click(screen.getByRole("button", { name: "AI Complete" }));

    expect(editorState.requestSuggestionAtCursor).toHaveBeenCalledWith(editorState.fakeEditor);
    expect(editorState.fakeEditor.executeEdits).toHaveBeenCalledWith("ai-autocomplete-button", [
      {
        range: {
          startLineNumber: 1,
          endLineNumber: 1,
          startColumn: 8,
          endColumn: 8,
        },
        text: 'Hello, World!")',
        forceMoveMarkers: true,
      },
    ]);
    expect(editorState.fakeEditor.pushUndoStop).toHaveBeenCalledTimes(2);
    expect(editorState.fakeEditor.focus).toHaveBeenCalledTimes(1);
  });
});
