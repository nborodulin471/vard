import type { editor } from "monaco-editor";

export interface CollaborationUser {
  clientId: string;
  name: string;
  color: string;
}

export interface MarkdownRemoteCursor {
  clientId: string;
  name: string;
  color: string;
  anchor: number;
  head: number;
}

export interface NotebookCollaboration {
  enabled: boolean;
  isConnected: boolean;
  collaborators: CollaborationUser[];
  error: string | null;
  bindMonaco: (cellId: number, editorInstance: editor.IStandaloneCodeEditor, initialSource: string) => () => void;
  getCellSource: (cellId: number, fallbackSource: string) => string;
  setCellSource: (cellId: number, nextSource: string, fallbackSource?: string) => void;
  observeCellSource: (cellId: number, fallbackSource: string, onChange: (nextSource: string) => void) => () => void;
  updateMarkdownCursor: (cellId: number, anchor: number, head: number) => void;
  clearMarkdownCursor: () => void;
  getMarkdownCursors: (cellId: number) => MarkdownRemoteCursor[];
}
